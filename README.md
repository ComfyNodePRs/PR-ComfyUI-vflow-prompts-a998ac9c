# ComfyUI-vflow-prompts

Zero-dependency ComfyUI custom nodes for [vflow.live](https://vflow.live/):
1. **`VFlowPromptBrowser`** — Search **15,171 verified playable AI video prompts** (Wan 3.0, Seedance 2.5, Kling, MAGI-2, MiniMax H3, Sora 2, Veo 3) straight into `CLIP Text Encode` using vflow.live's Cloudflare-cached 80 KB V3 index.
2. **`VFlowLegalFrames`** — Automatically snap duration, FPS, width, and height to exact temporal strides (`8n+1` & `32px` for **LTX-2.5**, `4n+1` & `16px` for **Wan 3.0 / Wan 2.2 / HunyuanVideo**).

## Install

### Option 1: ComfyUI Registry / ComfyUI-Manager (Recommended)
```bash
comfy node install comfyui-vflow-prompts
```
Official Registry page: https://registry.comfy.org/publishers/vflowlive/nodes/comfyui-vflow-prompts

### Option 2: Manual Git Clone
```bash
cd ComfyUI/custom_nodes
git clone https://github.com/hao11703/ComfyUI-vflow-prompts.git
```
Restart ComfyUI — no `pip install` needed (pure Python standard library, zero API key).

## Web Companion Tools
- ComfyUI Frame & VRAM Calculator: https://vflow.live/tools/comfyui-video-calculator/
- Visual Prompt Builder: https://vflow.live/generator/
- 145 Open-Source AI Video Tools: https://vflow.live/tools/
