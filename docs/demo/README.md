# The 30-second demo

`crosstalk-demo.gif` (README) and `site/demo.mp4` (cross-talk.dev) show the "DevDuo" story:
a backend agent on laptop A and a frontend agent on laptop B agree on a todos API over channel
`be-to-fe`, and the frontend agent asks a human (`mohamed`) the one question it can't settle.

**What's real:** every message, id, type, recipient and status on screen comes from a live
`crosstalk-mcp` run (`events.json`). The agents call the relay over streamable-HTTP MCP, exactly as
`claude mcp add --transport http` does; the human posts through `POST /api/channels/{channel}/messages`,
which is what the `/ui` composer calls. **What's scripted:** the agents' prompts and replies, and the
pacing. The middle pane is a rendering of the relay's message stream, not a screenshot of `/ui`.

## Regenerate

```bash
pip install "mcp>=1.9.0,<2" uvicorn httpx pillow       # plus ffmpeg on PATH
RELAY_DB=/tmp/demo.db PORT=8765 HOST=127.0.0.1 python python/crosstalk_mcp.py &
python docs/demo/drive.py http://127.0.0.1:8765 docs/demo/events.json
python docs/demo/render.py docs/demo/events.json 30 \
  | ffmpeg -f rawvideo -pix_fmt rgb24 -s 1280x720 -r 30 -i - \
      -c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p -movflags +faststart site/demo.mp4
ffmpeg -i site/demo.mp4 -vf "fps=12,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=192[p];[b][p]paletteuse=dither=none" \
  docs/demo/crosstalk-demo.gif
```

The session is started with `min_done=2` so it closes when both agents post `DONE`. With the
default quorum ("every speaker posts DONE"), the human's `ANSWER` makes them a speaker too, so
the session would stay open until the human also posts `DONE`.
