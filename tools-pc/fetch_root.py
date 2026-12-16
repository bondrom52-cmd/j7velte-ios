#!/usr/bin/env python3
"""Fetch the `ios-root` artifact for a run and unpack it, fast.

`gh run download` moves the 6 GiB zip at ~0.7 MB/s here; the blob storage
behind the zip answers Range requests, so this resolves the signed URL from the
API and runs download_parallel.py (8-12 connections) instead, then unzips the
parts and checks them against the build's SHA256SUMS.

  fetch_root.py --repo OWNER/REPO [--run RUNID] [--out DIR] [--threads 12]
                [--keep-zip]

With no --run it picks the newest successful `ios-root` run on any branch.
"""
import argparse
import glob
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
API = 'https://api.github.com'


GH_FALLBACKS = [
    r'C:\Users\blaze\AppData\Local\Microsoft\WinGet\Packages'
    r'\GitHub.cli_Microsoft.Winget.Source_8wekyb3d8bbwe\bin\gh.exe',
    r'C:\Program Files\GitHub CLI\gh.exe',
]


def gh_exe():
    env = os.environ.get('GH_EXE')
    if env and os.path.exists(env):
        return env
    try:
        subprocess.run(['gh', '--version'], check=True, capture_output=True)
        return 'gh'
    except Exception:
        for p in GH_FALLBACKS:
            if os.path.exists(p):
                return p
    sys.exit('gh.exe not found; set GH_EXE')


def gh(*args):
    return subprocess.run([gh_exe(), *args], check=True, capture_output=True, text=True).stdout


def signed_url(artifact_id, repo):
    url = f'{API}/repos/{repo}/actions/artifacts/{artifact_id}/zip'
    req = urllib.request.Request(url, headers={
        'Authorization': 'token ' + gh('auth', 'token').strip(),
        'Accept': 'application/vnd.github+json',
    })

    class Redirect(Exception):
        def __init__(self, target):
            self.target = target

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, r, fp, code, msg, headers, newurl):
            raise Redirect(newurl)

    opener = urllib.request.build_opener(NoRedirect)
    for method in ('HEAD', 'GET'):
        req.method = method
        try:
            with opener.open(req, timeout=60) as r:
                if r.status in (301, 302, 303, 307):
                    return r.headers['Location']
        except Redirect as e:
            return e.target
        except Exception:
            pass
    sys.exit('could not resolve the artifact download URL')


def newest_root_run(repo):
    rows = json.loads(gh('run', 'list', '-R', repo, '-w', 'ios-root', '-L', '20',
                         '--json', 'databaseId,status,conclusion'))
    for r in rows:
        if r['status'] == 'completed' and r['conclusion'] == 'success':
            return str(r['databaseId'])
    return None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def verify(dirname):
    sums = os.path.join(dirname, 'SHA256SUMS')
    if not os.path.exists(sums):
        print('no SHA256SUMS in', dirname)
        return 1
    bad = 0
    with open(sums) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            want, name = line.split(None, 1)
            name = os.path.basename(name.strip())
            path = os.path.join(dirname, name)
            if not os.path.exists(path):
                # SHA256SUMS also lists the aggregate ios-root.img and
                # ios-root.img.gz, which are not uploaded as artifacts: only
                # the .part* files have to be present.
                if '.part' in name:
                    print('missing', name)
                    bad += 1
                continue
            got = sha256_file(path)
            ok = got == want
            print(('OK   ' if ok else 'BAD  ') + name +
                  f'  {os.path.getsize(path) / 2**30:.2f} GiB')
            if not ok:
                print('     want', want, '\n     got ', got)
                bad += 1
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--run')
    ap.add_argument('--out', help='default: artifacts/ios-root-<run> next to this script')
    ap.add_argument('--threads', type=int, default=12)
    ap.add_argument('--keep-zip', action='store_true')
    args = ap.parse_args()

    run = args.run or newest_root_run(args.repo)
    if not run:
        sys.exit('no successful ios-root run')
    out = args.out or os.path.join(HERE, 'artifacts', 'ios-root-' + run)
    os.makedirs(out, exist_ok=True)
    print('run', run, '->', out)

    if glob.glob(os.path.join(out, '*.part*')) and os.path.exists(os.path.join(out, 'SHA256SUMS')):
        print('parts already unpacked, verifying them')
        return verify(out)

    arts = json.loads(gh('api', f'repos/{args.repo}/actions/runs/{run}/artifacts'))
    mine = [a for a in arts.get('artifacts', []) if a['name'] == 'ios-root']
    if not mine:
        sys.exit('run has no ios-root artifact')
    art = mine[0]
    print(f'artifact {art["id"]} {art["size_in_bytes"]} bytes '
          f'({art["size_in_bytes"] / 2**30:.2f} GiB)')

    url = signed_url(art['id'], args.repo)
    zip_path = os.path.join(out, 'ios-root.zip')
    if not (os.path.exists(zip_path) and os.path.getsize(zip_path) == art['size_in_bytes']):
        t0 = time.time()
        rc = subprocess.run([sys.executable, '-X', 'utf8',
                             os.path.join(HERE, 'download_parallel.py'),
                             url, zip_path, str(args.threads)]).returncode
        if rc != 0:
            sys.exit(f'download failed (rc {rc})')
        print(f'downloaded in {(time.time() - t0) / 60:.1f} min')
    if os.path.getsize(zip_path) != art['size_in_bytes']:
        sys.exit('zip size mismatch')
    print('zip sha256', sha256_file(zip_path))

    t0 = time.time()
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        print('zip holds', names)
        for n in names:
            print('  extracting', n)
            z.extract(n, out)
    print(f'extracted in {(time.time() - t0) / 60:.1f} min')
    if not args.keep_zip:
        os.remove(zip_path)

    return verify(out)


if __name__ == '__main__':
    sys.exit(main())
