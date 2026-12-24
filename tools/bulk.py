"""Shared: stream a CourtListener bulk-data CSV from S3, resuming dropped connections."""
import csv, subprocess, sys, threading, time, urllib.request

BASE = "https://com-courtlistener-storage.s3-us-west-2.amazonaws.com/bulk-data"
SNAPSHOT = "2026-09-30"
csv.field_size_limit(1 << 30)


def _feed(url, out):
    pos, size = 0, None
    while size is None or pos < size:
        try:
            req = urllib.request.Request(url, headers={"Range": "bytes=%d-" % pos})
            with urllib.request.urlopen(req, timeout=120) as r:
                if size is None:
                    size = int(r.headers["Content-Range"].split("/")[1])
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    out.write(b)
                    pos += len(b)
        except BrokenPipeError:
            return
        except OSError as e:
            print("retry at %d: %s" % (pos, e), file=sys.stderr, flush=True)
            time.sleep(5)
    out.close()


def rows(name):
    p = subprocess.Popen(["lbzip2", "-dc"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    threading.Thread(target=_feed, args=("%s/%s-%s.csv.bz2" % (BASE, name, SNAPSHOT), p.stdin), daemon=True).start()
    lines = (l.decode("utf-8", "replace") for l in p.stdout)
    r = csv.reader(lines, escapechar="\\", doublequote=False)
    head = next(r)
    ix = {h: i for i, h in enumerate(head)}
    for row in r:
        if len(row) == len(head):
            yield ix, row
    if p.wait():
        raise RuntimeError("decompression failed: " + name)
