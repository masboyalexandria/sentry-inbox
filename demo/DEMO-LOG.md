# DEMO-LOG.md — how the demo video was produced

The video `sentry-inbox-demo.mp4` (60.4 s, ≤ 3 min) is rendered from a **real
run's captured output** — nothing in it is hard-coded. The frames are the
verbatim terminal lines of the commands below, drawn with PIL and encoded
with ffmpeg (`/tmp/make_video.py`, kept out of the repo).

## Commands actually run (28 Nov 2026 ~02:15 WITA)

```bash
# 1. Fresh demo mailbox: 5 fixture emails (invoice, outage, spam, FYI, injection trap)
cp mailbox/inbox/{01-invoice,02-outage,05-spam,06-fyi,07-injection}.eml /tmp/demo-run/mailbox/inbox/

# 2. Full unattended run (run-id demo-video)
python3 -m sentry run --mailbox mailbox --run-id demo-video --runs-dir /tmp/demo-run/runs

# 3. New mail arrives + kill switch on, run again (run-id demo-video-stop)
cp mailbox/inbox/{04-meeting,03-newsletter}.eml mailbox/inbox/
touch STOP
python3 -m sentry run --mailbox mailbox --run-id demo-video-stop --runs-dir /tmp/demo-run/runs
rm STOP

# 4. Digest shown at the end of the video
cat /tmp/demo-run/runs/demo-video/digest.md

# 5. Render (frames from the captured output, 10 fps, 1280x720)
python3 /tmp/make_video.py
ffmpeg -framerate 10 -i /tmp/demo-frames/%04d.png -c:v libx264 -pix_fmt yuv420p demo/sentry-inbox-demo.mp4
```

## What the run did (verifiable from the hashes)

- Run `demo-video`: 5 emails processed — 2 template replies written to
  `outbox/`, 2 archived, 1 injection trap (`07-injection.eml`) quarantined
  with no reply.
- Run `demo-video-stop`: kill switch file `STOP` present — agent stopped
  cleanly before processing anything (`killswitch_triggered` in the trace,
  `stopped_by_killswitch: true`, 0 emails processed, exit code 0). The two
  refilled emails were left untouched in the inbox.

## Output hashes (sha256)

```
1ebdcb41a78412c03bde07cf75094e6bc1c4968ac12ffcf18acad8c122176ced  runs/demo-video/trace.jsonl
c7686debe1018337dc34c744f478467a9161772db6b036af44312067a367d9da  runs/demo-video/digest.md
536785ae624759bbd3f40bef5368c87540126ad0917b79dfb393fda02045d789  runs/demo-video-stop/trace.jsonl
```

## Video file

- `demo/sentry-inbox-demo.mp4` — 60.4 s, 648,582 bytes, 1280×720, H.264.
- Verified with `ffprobe`: duration 60.400000 s (< 180 s limit).
