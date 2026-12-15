# VITON-HD evaluation for Wearmix virtual try-on (research only)

_2026-12-15 · Sources: github.com/shadow2496/VITON-HD (code audited at HEAD, blobless clone),
arXiv:2103.16874 (CVPR 2021), GitHub API license metadata for IDM-VTON/CatVTON.
No checkpoints were downloaded and no model was run — see §3 for why._

## 1. Repository audit

VITON-HD is a three-stage GAN pipeline (all in `networks.py`, 526 lines):

1. **SegGenerator** — predicts the post-try-on human parsing map at 256×192 from
   the garment (masked), clothing-agnostic parsing, pose render, and noise.
2. **GMM (Geometric Matching Module)** — Siamese feature extraction +
   correlation + regression predicts a TPS warp (5×5 control grid) that fits
   the garment to the target clothing region, applied at full resolution.
3. **ALIASGenerator** — ResNet generator with ALIASNorm (segmentation- and
   misalignment-conditioned spectral+instance normalization) synthesizes the
   final 1024×768 image from person-agnostic image + pose + warped garment.

**Preprocessing (the catch):** the repo ships *no inference-time preprocessing
code*. `datasets.py` loads precomputed tensors from disk produced by external
tools: 20-class human parsing maps (LIP-style labels), clothing-agnostic
replacements (implemented in `datasets.py:get_img_agnostic/get_parse_agnostic`
— torso/neck/arms masked using parsing + OpenPose keypoints), OpenPose
rendered pose images + keypoint JSONs, and garment cloth masks. Running it on
arbitrary Wearmix photos means supplying your own parser (e.g. SCHP/
Graphonomy-class model) and pose estimator first.

**Checkpoints/dimensions:** `seg_final.pth`, `gmm_final.pth`, `alias_final.pth`
(~hundreds of MB total, distributed via Google Drive — **not downloaded for
this evaluation**). Fixed I/O: person/garment resized to **1024×768 (H×W)**,
GMM/seg operated at 256×192. Test entry point is `test.py` over a pairs file.

**Dependencies:** Python 3.8-era stack — PyTorch ≥1.6, torchvision, CUDA ≥9.2,
opencv-python, torchgeometry. `.cuda()` is hardcoded throughout
(`test.py`, `networks.py:385`) — as-is it requires an NVIDIA GPU; a CPU port
is possible in principle but the 1024×768 ALIAS generator on CPU is minutes
per image at best.

## 2. Compatibility with Wearmix

| Aspect | Assessment |
|---|---|
| Backend fit | Can run as an **independent GPU sidecar** (own venv/container) called by the existing try-on worker via HTTP — the current provider seam (`VirtualTryOnService.generate`) already accommodates this. No FastAPI/DB/worker changes needed beyond a new provider class. |
| Main-app deps | Must **not** enter the FastAPI env (old PyTorch/CUDA stack conflicts with the slim CPU image) — sidecar only. |
| Preprocessing debt | **High**: need human-parsing model + pose rendering to OpenPose format. Our YOLOv8n-pose landmarks cover keypoints (different ordering/rendering — an adapter that draws the OpenPose-style pose image is feasible) but parsing (20-class garment/arm/leg segments) has no equivalent in the current stack. |
| Input domain | Trained on the VITON dataset: **frontal-view women wearing tops** vs flat shop garment photos. Menswear, jackets/coats (thin-structure, zips, lapels), mirror selfies with phone in hands, and non-frontal poses are out-of-domain. Inputs are center-cropped/resized to 3:4 — arbitrary Wearmix aspect ratios lose content. |
| Multiple garments / lower body | **Unsupported** — single upper-body garment only (by design). Trousers, dresses, shoes, layering all out of scope. |
| Hands in front of torso | The clothing-agnostic step masks arms/hands entirely, forcing the generator to hallucinate them — phone-selfie poses (hands at chest) are a known weak case and our most common photo type. |
| EC2 CPU instance | **Not viable** as-is (hardcoded CUDA; even ported, CPU inference is impractical). Needs a GPU instance (e.g. g4dn.xlarge, ~8 GB+ VRAM class) as a separate service. |
| Licensing | **CC BY-NC 4.0** (LICENSE file + README): code, weights and dataset are non-commercial. Cannot ship in a commercial beta or redistribute weights without verified permission from the authors. |

## 3. Testing with real Wearmix images — not executed (by instruction)

Per your constraint (*do not download large checkpoints without approval*) and
the absence of a GPU in this environment, no VITON-HD inference was run.
Expected requirements to test your selfie + beige jacket photo would be:
human parsing of the selfie, OpenPose estimation, agnostic masking (which
would erase the phone/hands region), garment mask extraction (our rembg
cutout could supply this), and a CUDA GPU. Based on the training domain, the
likely outcome on that input is poor: menswear jacket + phone-in-hands selfie
is doubly out-of-domain. Any future GPU spike should budget for building the
parsing/pose preprocessing first — that is the majority of the work, not the
network forward passes.

## 4. Comparison: VITON-HD vs IDM-VTON vs CatVTON

| | VITON-HD | IDM-VTON | CatVTON |
|---|---|---|---|
| Architecture | GAN (TPS warp + ALIAS generator) | Diffusion (SDXL inpainting + dense pose + garment encoder) | Diffusion (SD1.5 attention-based masking, no pose/parsing) |
| Training data | VITON (women's tops) | VITON-HD + DressCode (broader, incl. menswear categories) | VITON-HD + DressCode (same broader set) |
| Preprocessing | Parsing + OpenPose (not in repo) | SCHP parsing + DensePose | **None** — just person + garment images |
| GPU | CUDA required as-is; ~8 GB class (estimate, not measured here) | ~8–12 GB class | ~8 GB class; fastest of the three per literature |
| Multi-garment / lower body | No (single upper) | Upper/lower/dressesumar (single item per pass) | Single item per pass, upper/lower/full |
| License | **CC BY-NC 4.0** (verified in LICENSE) | **CC BY-NC-SA 4.0** code+checkpoints (README verified) | **Not declared** in GitHub API metadata (NOASSERTION) — must verify the Hugging Face model card before any use; do not assume MIT |
| Commercial beta | ✗ (NC) | ✗ (NC-SA) | ❓ pending license verification |

All three require a GPU service; none fits the current CPU EC2. Speed/quality
figures above are from the respective papers/repos, not measured here.

## 5. Recommendation

1. **Do not integrate VITON-HD** — CC BY-NC blocks commercial use, and its
   women's-tops domain + parsing/OpenPose preprocessing debt make it the
   weakest fit of the three for Wearmix's menswear/jacket/selfie inputs.
2. **Do not adopt IDM-VTON** for the same licensing reason (NC-SA) unless the
   authors grant commercial terms.
3. **CatVTON is the only candidate worth a spike** — *after* verifying its
   model-card license permits commercial use: no pose/parsing preprocessing
   (fits our existing photo flow), lighter GPU footprint, trained on the
   broader DressCode set. Spike shape: small GPU instance (g4dn.xlarge),
   sidecar container with just the inference service, called from the existing
   worker behind `VIRTUAL_TRYON_PROVIDER=catvton`.
4. **Until then, keep `composite` as the labelled fallback** — it's free,
   private, and now landmark-aligned; present it honestly as a preview, not a
   photorealistic try-on. Gemini image generation remains available behind
   `VIRTUAL_TRYON_PROVIDER=gemini` for paid-quality results.

No production code was changed for this evaluation; the composite provider,
worker, and API contracts are untouched.
