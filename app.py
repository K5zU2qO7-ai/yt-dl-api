import os
import shutil
import tempfile
from urllib.parse import quote
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
import yt_dlp

app = FastAPI()


class DownloadRequest(BaseModel):
    url: str
    mode: str = "mp4"


def cleanup_dir(path: str):
    shutil.rmtree(path, ignore_errors=True)


@app.get("/")
def health():
    return {"status": "ok"}


@app.post("/download")
def download(req: DownloadRequest, bg: BackgroundTasks):
    tmp_dir = tempfile.mkdtemp(prefix="yt_")
    outtmpl = os.path.join(tmp_dir, "output.%(ext)s")

    if req.mode == "mp3":
        ydl_opts = {
            "outtmpl": outtmpl,
            "noplaylist": True,
            "quiet": True,
            "format": "bestaudio/best",
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }
            ],
        }
    else:
        ydl_opts = {
            "outtmpl": outtmpl,
            "noplaylist": True,
            "quiet": True,
            "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "merge_output_format": "mp4",
        }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(req.url, download=True)
            title = info.get("title") or "download"
            safe_title = (
                "".join(c for c in title if c not in r'\/:*?"<>|').strip() or "download"
            )

        files = os.listdir(tmp_dir)
        if not files:
            cleanup_dir(tmp_dir)
            raise HTTPException(status_code=500, detail="出力ファイルが生成されませんでした")

        filepath = os.path.join(tmp_dir, files[0])
        ext = os.path.splitext(filepath)[1].lstrip(".") or req.mode
        encoded = quote(f"{safe_title}.{ext}")

        bg.add_task(cleanup_dir, tmp_dir)
        return FileResponse(
            filepath,
            media_type="application/octet-stream",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"},
        )
    except HTTPException:
        raise
    except Exception as e:
        cleanup_dir(tmp_dir)
        raise HTTPException(status_code=400, detail=str(e))
