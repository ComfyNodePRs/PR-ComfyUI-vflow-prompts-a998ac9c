"""
ComfyUI-vflow-prompts — Zero-dependency ComfyUI Custom Nodes for vflow.live
1. VFlowPromptBrowser: Search 15,171 verified playable prompts from Cloudflare-cached V3 index
2. VFlowLegalFrames: Compute exact 8n+1 (LTX-2.5) / 4n+1 (Wan 3.0 & HunyuanVideo) frames + 32px/16px snapped WxH
"""
import json
import os
import re
import struct
import subprocess
import tempfile
import urllib.request

ORIGIN = "https://vflow.live"
V3_BASE = f"{ORIGIN}/data/v3-20261213/all/"
CACHE_DIR = os.path.join(tempfile.gettempdir(), "vflow_comfyui_cache")
os.makedirs(CACHE_DIR, exist_ok=True)


def _http_get_bytes(url: str) -> bytes:
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36", "Accept": "*/*"}
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read()
    except Exception:
        return subprocess.check_output(["curl", "-sSfL", "--compressed", "-A", headers["User-Agent"], url], timeout=25)


def _fetch_cached(rel_path: str) -> bytes:
    safe = rel_path.replace("/", "_")
    local = os.path.join(CACHE_DIR, safe)
    if os.path.exists(local) and os.path.getsize(local) > 0:
        with open(local, "rb") as f:
            return f.read()
    data = _http_get_bytes(f"{V3_BASE}{rel_path}")
    with open(local, "wb") as f:
        f.write(data)
    return data


def _load_v3():
    b = _fetch_cached("filter.bin")
    hdr_len, hdr_pad = struct.unpack("<II", b[:8])
    hdr = json.loads(b[8 : 8 + hdr_len].decode("utf-8"))
    n = hdr["n"]
    off = 8 + hdr_len + hdr_pad
    cam = struct.unpack(f"<{n}I", b[off : off + n * 4]); off += n * 4
    lit = struct.unpack(f"<{n}I", b[off : off + n * 4]); off += n * 4
    cat = struct.unpack(f"<{n}I", b[off : off + n * 4]); off += n * 4
    meta = struct.unpack(f"<{n}H", b[off : off + n * 2])
    return hdr, cam, lit, cat, meta


class VFlowPromptBrowserNode:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "query": ("STRING", {"default": "cinematic", "multiline": False}),
                "model": (["any", "wan-3", "seedance-2-5", "kling", "magi-2", "minimax-h3", "sora-2", "veo-3", "grok-imagine"],),
                "camera": (["any", "orbit", "tracking", "push-in", "pull-out", "aerial/drone", "dolly", "handheld", "macro", "slow motion"],),
                "result_index": ("INT", {"default": 0, "min": 0, "max": 50}),
            }
        }

    RETURN_TYPES = ("STRING", "STRING", "STRING")
    RETURN_NAMES = ("prompt_text", "vflow_url", "video_mp4_url")
    FUNCTION = "fetch_prompt"
    CATEGORY = "vflow.live"

    def fetch_prompt(self, query, model, camera, result_index):
        hdr, cam_arr, _, cat_arr, meta_arr = _load_v3()
        lines = _fetch_cached("search.txt").decode("utf-8", "replace").split("\n")
        q = (query or "").strip().lower()
        mod_idx = hdr["mod"].index(model) if model != "any" and model in hdr["mod"] else -1
        cam_idx = next((i for i, c in enumerate(hdr["cam"]) if camera != "any" and camera.lower() in c.lower()), -1)
        cm = (1 << cam_idx) if cam_idx >= 0 else 0

        hits = []
        for i in range(hdr["n"]):
            if mod_idx >= 0 and (meta_arr[i] & 15) != mod_idx:
                continue
            if cm and (cam_arr[i] & cm) == 0:
                continue
            if q and q not in (lines[i] if i < len(lines) else ""):
                continue
            hits.append(i)
            if len(hits) > result_index:
                break

        if not hits:
            return ("", f"{ORIGIN}/browse/", "")

        row_i = hits[min(result_index, len(hits) - 1)]
        cs = hdr.get("chunkSize", 512)
        ci = row_i // cs
        chunk = json.loads(_fetch_cached(f"chunks/c-{ci:03d}.json").decode("utf-8"))
        row = chunk["r"][row_i - ci * cs]
        mod_slug = hdr["mod"][meta_arr[row_i] & 15]
        km = cat_arr[row_i]
        cat_candidates = []
        tmp = km
        while tmp:
            lsb = tmp & -tmp
            cat_candidates.append(hdr["catslug"][lsb.bit_length() - 1])
            tmp &= tmp - 1
        if not cat_candidates:
            cat_candidates = ["cinematic-realistic"]
        vid_url = row[4] if str(row[4]).startswith("http") else f"https://video.twimg.com{row[4]}"

        # Fetch canonical prompt text from vflow.live (try all category bits if multi-category)
        page_url = f"{ORIGIN}/prompts/{mod_slug}/{cat_candidates[0]}/{row[0]}/"
        html = ""
        for cat_slug in cat_candidates:
            cand = f"{ORIGIN}/prompts/{mod_slug}/{cat_slug}/{row[0]}/"
            try:
                html = _http_get_bytes(cand).decode("utf-8", "replace")
                page_url = cand
                break
            except Exception:
                continue
        m = re.search(r'<pre class="prompt" id="prompt-body"[^>]*>([\s\S]*?)</pre>', html)
        prompt_text = m.group(1).strip() if m else row[1]
        for k, v in [("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'")]:
            prompt_text = prompt_text.replace(k, v)
        return (prompt_text, page_url, vid_url)


class VFlowLegalFramesNode:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": (["ltx-2-5 (8n+1, 32px)", "wan-3 / wan-2.2 (4n+1, 16px)", "hunyuan (4n+1, 16px)"],),
                "seconds": ("FLOAT", {"default": 5.0, "min": 1.0, "max": 20.0, "step": 0.5}),
                "fps": ("INT", {"default": 24, "min": 8, "max": 60}),
                "width": ("INT", {"default": 1280, "min": 256, "max": 2048, "step": 16}),
                "height": ("INT", {"default": 720, "min": 256, "max": 2048, "step": 16}),
            }
        }

    RETURN_TYPES = ("INT", "INT", "INT", "FLOAT")
    RETURN_NAMES = ("valid_frames", "snapped_width", "snapped_height", "actual_seconds")
    FUNCTION = "compute"
    CATEGORY = "vflow.live"

    def compute(self, model, seconds, fps, width, height):
        step, res_step = (8, 32) if model.startswith("ltx") else (4, 16)
        raw_f = round(seconds * fps)
        frames = max(1, round((raw_f - 1) / step)) * step + 1
        w = max(256, round(width / res_step) * res_step)
        h = max(256, round(height / res_step) * res_step)
        return (int(frames), int(w), int(h), round(frames / fps, 2))


NODE_CLASS_MAPPINGS = {
    "VFlowPromptBrowser": VFlowPromptBrowserNode,
    "VFlowLegalFrames": VFlowLegalFramesNode,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "VFlowPromptBrowser": "vflow.live Prompt Browser (15k Prompts)",
    "VFlowLegalFrames": "vflow.live Legal Video Frames (8n+1 / 4n+1)",
}
