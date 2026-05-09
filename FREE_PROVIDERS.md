# Free & Free-Tier Image Generation Providers
## For Batch Pipeline — 5,000 Image Target (84 characters × scenes)
_Researched: May 2026 | Maintained by: nyc-tech_

---

## Strategy Summary

For 5,000 images, the recommended provider chain in priority order:

1. **Together.ai FLUX.1-schnell-Free** — unlimited for 3 months on signup (best starting point)
2. **NVIDIA NIM** — rate-limited free, 40 req/min, no credit expiry
3. **Cloudflare Workers AI** — 10,000 neurons/day free (≈ ~190 images/day with SDXL-Lightning)
4. **Hugging Face Inference API** — 100K monthly provider credits free
5. **Segmind** — $5 free credits on signup (~625 images at Schnell pricing)
6. **fal.ai** — promotional credits on signup
7. **Replicate** — 50 free images/month
8. **Getimg.ai** — 100 credits/month free
9. **Ideogram** — 10 slow credits/day free (web only; API requires Plus tier)

**Banana.dev is DEAD** — shut down March 31, 2024. Do not use.

---

## Provider Details

---

## 1. NVIDIA NIM API
- **URL:** https://build.nvidia.com/models
- **Free tier:** Rate-limited free access — no credit card required, no expiry timer. Originally 1,000 credits on signup (up to 5,000 total); as of 2025 the system shifted to pure rate limiting with no hard credit cap.
- **API key:** Required (free NVIDIA Developer Program account at build.nvidia.com)
- **Endpoint:** `https://integrate.api.nvidia.com/v1/` (OpenAI-compatible)
- **Best models:**
  - `nvidia/flux.1-dev` — FLUX.1 Dev (high quality)
  - `nvidia/flux.1-schnell` — FLUX.1 Schnell (fast)
  - `nvidia/flux.2-klein-4b` — FLUX.2 Klein distilled (fast + editing)
  - `stability/stable-diffusion-3.5-large`
- **Rate limit:** 40 requests/minute per model
- **Image gen endpoint:** `POST https://integrate.api.nvidia.com/v1/images/generations`
- **How to sign up:** https://build.nvidia.com → Create free NVIDIA Developer account → Generate API key
- **Notes:** OpenAI-compatible — just swap `base_url` and `api_key` in the OpenAI Python SDK. 80+ models available. No credit card needed. Best for high-quality Flux Dev runs when rate limits allow. At 40 RPM = 2,400/hour theoretical max, but throttled per account in practice.

---

## 2. Together.ai
- **URL:** https://api.together.ai
- **Free tier:** 3 months unlimited access to `FLUX.1-schnell-Free` endpoint (promotional, started Oct 2024). Also $25 free credits on signup for other models.
- **API key:** Required (free account)
- **Endpoint:** `https://api.together.xyz/v1/images/generations`
- **Best models:**
  - `black-forest-labs/FLUX.1-schnell-Free` — FREE unlimited for 3 months
  - `black-forest-labs/FLUX.1-schnell` — paid turbo endpoint ($0.0014/image)
  - `black-forest-labs/FLUX.1-dev` — paid ($0.025/image)
  - `black-forest-labs/FLUX1.1-pro` — paid premium
- **Rate limit:** Not published for free tier; paid tier unlocks higher limits
- **How to sign up:** https://api.together.ai → Sign Up free → get API key
- **Notes:** HIGHEST PRIORITY for pipeline. The `FLUX.1-schnell-Free` endpoint is the single best free option — fast, high quality, no per-image credit cost during the 3-month promo. Verify promo is still active at signup. $25 credit also covers other models. After 3 months, Schnell paid is only $0.0014/image — extremely cheap.

---

## 3. Cloudflare Workers AI
- **URL:** https://developers.cloudflare.com/workers-ai/
- **Free tier:** 10,000 Neurons/day at no charge (resets daily at 00:00 UTC). Free tier requires Cloudflare account (free).
- **API key:** Required (Cloudflare account + Workers AI API token)
- **Endpoint:** `https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/@cf/{model-name}`
- **Best models:**
  - `@cf/black-forest-labs/flux-1-schnell` — FLUX.1 Schnell (~190 images/day free)
  - `@cf/stabilityai/stable-diffusion-xl-base-1.0` — SDXL Base
  - `@cf/bytedance/stable-diffusion-xl-lightning` — SDXL Lightning (very fast)
  - `@cf/black-forest-labs/flux-2-dev` — FLUX.2 Dev
- **Rate limit:** Free tier: 10,000 Neurons/day. FLUX Schnell costs ~52.8 Neurons per 512x512 tile → ~189 images/day free.
- **Pricing above free:** $0.011 per 1,000 Neurons (paid plan)
- **How to sign up:** cloudflare.com → free account → Workers & Pages → Workers AI
- **Notes:** Good reliable daily drip of free images. Deploy a Worker that wraps the AI binding to get a simple POST endpoint. No cold starts. Can deploy to 100+ PoPs. SDXL Lightning is especially fast. Free tier is permanent (not a trial).

---

## 4. Hugging Face Inference Providers API
- **URL:** https://huggingface.co
- **Free tier:** 100,000 Inference Provider credits/month (~$0.10 value). PRO tier: 2,000,000 credits/month ($9/month). Credits consumed quickly with image models — users report exhausting free tier in ~4 days of active image generation.
- **API key:** Required (HF account, free)
- **Endpoint:** `https://api-inference.huggingface.co/models/{model-id}` (legacy) or via `InferenceClient` with provider routing
- **Best models:**
  - `black-forest-labs/FLUX.1-schnell` — fast, free weight
  - `black-forest-labs/FLUX.1-dev` — higher quality (gated, requires acceptance)
  - `stabilityai/stable-diffusion-xl-base-1.0`
- **Rate limit:** Undocumented; soft limits, returns HTTP 429 with `Retry-After` header. Free tier exhausted quickly.
- **How to sign up:** huggingface.co → Sign Up → Settings → Access Tokens → New token (read)
- **Notes:** Useful as a fallback/overflow. Free credits burn fast with image gen. Use the `InferenceClient` library for cleaner provider routing. PRO at $9/mo gives 20x credits. FLUX.1-dev requires accepting the license on the model page before API access works.

---

## 5. Segmind
- **URL:** https://www.segmind.com
- **Free tier:** $5 free credits on signup (no credit card required). At $0.008/image for Flux Schnell → ~625 free images.
- **API key:** Required (free account)
- **Endpoint:** `https://api.segmind.com/v1/{model-slug}`
- **Best models:**
  - `flux-schnell` — $0.008/image
  - `flux-dev` — ~$0.025/image
  - `sdxl1.0-txt2img`
  - `ideogram-3.0` — available on Segmind
- **Rate limit:** Not published; pay-as-you-go
- **How to sign up:** segmind.com → Sign Up → API Keys
- **Notes:** Good free-credits provider. Competitive pricing after free credits — Schnell at $0.008 is among the cheapest. Supports fine-tuned models, ControlNet, and consistent character generation via their platform. Good for batch after free credits run out.

---

## 6. fal.ai
- **URL:** https://fal.ai
- **Free tier:** Promotional credits on new account signup (amount varies; reported as enough for meaningful testing). No permanent free tier — pay-per-use after credits.
- **API key:** Required (free account)
- **Endpoint:** `https://fal.run/{model-path}` or via `fal-client` Python/JS SDK
- **Best models:**
  - `fal-ai/flux/dev` — $0.025/image
  - `fal-ai/flux/schnell` — $0.003/image
  - `fal-ai/flux-pro/v1.1` — premium
  - `fal-ai/stable-diffusion-v3-medium`
- **Rate limit:** Soft limits per plan tier; HTTP 429 with `Retry-After` header
- **How to sign up:** fal.ai → Sign Up → Dashboard → API Keys
- **Notes:** Fast inference, no cold starts, good SDK. 600+ models available including video. Schnell at $0.003/image is very competitive after free credits. Good for consistent character work via img2img and ControlNet variants. Check dashboard for current signup credit amount.

---

## 7. Fireworks.ai
- **URL:** https://fireworks.ai
- **Free tier:** $1 free starter credits. Free API access at 10 RPM without payment method.
- **API key:** Required (free account)
- **Endpoint:** `https://api.fireworks.ai/inference/v1/images/generations` (OpenAI-compatible)
- **Best models:**
  - `accounts/fireworks/models/flux-1-schnell-fp8` — FLUX.1 Schnell ($0.0014/image)
  - `accounts/fireworks/models/stable-diffusion-xl-1024-v1-0`
- **Rate limit:** Free: 10 RPM; with payment method: up to 600 RPM; Business: custom
- **How to sign up:** fireworks.ai → Sign Up → API Keys
- **Notes:** Primarily an LLM inference platform — image gen is available but not the core focus. FLUX Schnell at $0.0014/image is the cheapest Schnell pricing available. $1 free = ~714 images at Schnell pricing. Add payment method to unlock higher rate limits even at zero spend.

---

## 8. Replicate
- **URL:** https://replicate.com
- **Free tier:** 50 free image generations/month for new accounts (resets monthly). No credit card required for free tier.
- **API key:** Required (free account)
- **Endpoint:** `https://api.replicate.com/v1/predictions`
- **Best models:**
  - `black-forest-labs/flux-schnell` — $0.003/image paid
  - `black-forest-labs/flux-dev` — $0.025/image paid
  - `black-forest-labs/flux-1.1-pro` — paid
  - `stability-ai/sdxl`
- **Rate limit:** Free tier: limited to ~50 images/month; paid tier: higher
- **How to sign up:** replicate.com → Sign In (GitHub OK) → Account → API Tokens
- **Notes:** Very easy to use, huge model catalog. 50 free/month is limited for a 5,000-image pipeline but useful for testing prompts. Also supports fine-tuning FLUX with LoRA for consistent characters. Paid pricing at $0.003-0.025/image is competitive.

---

## 9. Getimg.ai
- **URL:** https://getimg.ai
- **Free tier:** 100 credits/month free (resets monthly). 1 credit = 1 standard image; FLUX uses ~6 credits/image. So free tier = ~100 standard images or ~16 FLUX images/month.
- **API key:** Required — NOTE: API is a SEPARATE product from the subscription. Create a second account specifically for API access at the API signup page.
- **Endpoint:** `https://api.getimg.ai/v1/stable-diffusion-xl/text-to-image` (SDXL) or `/flux/text-to-image`
- **Best models:**
  - FLUX.1 Schnell (via API)
  - SDXL
  - SD 1.5 (many fine-tuned variants)
- **Rate limit:** Not published
- **How to sign up:** getimg.ai → Sign Up → API tab (separate account) → API Keys
- **Notes:** The API product is decoupled from the subscription UI — you need a separate API account. Free tier is small (100 credits/month). Personal use only on free plan; commercial requires paid. Useful for SD 1.5 fine-tuned model variety. Pricing: $0.0006–$0.015 per million pixel-steps.

---

## 10. Ideogram.ai
- **URL:** https://ideogram.ai
- **Free tier:** 10 slow credits/day on web (~40 slow-queue images/week). API access requires Plus plan ($15/month minimum).
- **API key:** Required; API only on paid plans ($15+/month)
- **Endpoint:** `https://api.ideogram.ai/generate`
- **Best models:**
  - Ideogram 3.0 — excellent text rendering, strong aesthetics
- **Rate limit:** Default: 10 in-flight requests; higher via partnership
- **API pricing:** $0.03/image (Turbo), $0.09/image (Quality)
- **How to sign up:** ideogram.ai → Sign Up (free for web) → Upgrade to Plus for API
- **Notes:** NOT free for API use. The web free tier (10 slow credits/day) is web-only. Best-in-class for text rendering within images (titles, watermarks, labels). Worth the paid API access if your pipeline needs text in images. Volume discounts via partnership@ideogram.ai.

---

## 11. Playground.ai
- **URL:** https://playgroundai.com
- **Free tier:** 10 images every 3 hours on web. No public API for free tier.
- **API key:** No published public API (web product only as of 2026)
- **Endpoint:** Not publicly available
- **Best model:** Playground v3 (strong aesthetics, design-focused)
- **Rate limit:** Free web: 10 images/3 hours
- **How to sign up:** playgroundai.com → Sign Up
- **Notes:** No usable API for pipeline automation. Web-only product. Useful for manual creative direction / reference image generation, not batch automation. Pro: $12/month, 1,000 images/day. Skip for the pipeline.

---

## 12. Stability AI
- **URL:** https://platform.stability.ai
- **Free tier:** 25 free credits/month on the platform (enough for ~25 basic images). API requires a paid API key after free credits.
- **API key:** Required (account at platform.stability.ai)
- **Endpoint:** `https://api.stability.ai/v2beta/stable-image/generate/core`
- **Best models:**
  - Stable Diffusion 3.5 Large (upgraded from SD 3.0 automatically as of April 2025)
  - SDXL (deprecated in some endpoints)
- **Rate limit:** Based on credit tier
- **Pricing:** $0.01/credit; API membership $20/month with 6,000 credits (~$0.0033/image)
- **How to sign up:** platform.stability.ai → Create Account → API Keys
- **Notes:** Free tier is very limited (25 credits/month). The $20/month API membership is the practical entry point at 6,000 credits = 6,000 basic images/month. Community License allows self-hosted use unlimited for orgs under $1M revenue. For self-hosted SD, use the weights directly instead. Not worth paying for API when Fireworks/Together are cheaper.

---

## 13. Adobe Firefly
- **URL:** https://developer.adobe.com/firefly-services/docs/firefly-api/
- **Free tier:** 25 Generative Credits/month on web consumer plan. NO free API tier — enterprise agreement required for API access.
- **API key:** Required; enterprise contract only (no self-serve API key)
- **Endpoint:** `https://firefly-api.adobe.io/v3/images/generate`
- **Best model:** Firefly Image 4 (commercially safe — trained on licensed content only)
- **Rate limit:** Enterprise-defined
- **Minimum cost:** ~$1,000/month enterprise commitment
- **How to sign up:** Must contact Adobe Sales for API access
- **Notes:** SKIP for this pipeline. No free API tier, enterprise-only, expensive minimum commitment. Only advantage is commercially safe training data (relevant for stock licensing, not for this use case). The web free tier (25 credits/month) is web-only.

---

## 14. Dezgo.com
- **URL:** https://dezgo.com / API docs: https://dev.dezgo.com
- **Free tier:** Web interface has unlimited free image generation (no account required). API requires an API key and paid account balance.
- **API key:** Required for API (X-Dezgo-Key header); NOT required for web scraping the web interface
- **Endpoint:** `https://api.dezgo.com/text2image`
- **Best models:**
  - FLUX.1 Schnell (via API)
  - SD 1.5 variants (many fine-tuned models)
  - SDXL
- **Rate limit:** Not published; pay-as-you-go
- **Pricing:** ~$0.0019/image (SD default params), varies with resolution/steps
- **How to sign up:** dezgo.com/account → New API Key
- **Notes:** The web UI is free with no key — useful for manual testing. API is paid (prepaid balance). Very cheap pricing ($0.0019/image at default settings). Large selection of SD 1.5 fine-tuned models. Good for high-volume cheapest-possible SD1.5 runs. NOT a "no-key needed" API as originally assumed — the web interface is free, the API requires a key.

---

## 15. Prodia.com
- **URL:** https://prodia.com / API docs: https://docs.prodia.com
- **Free tier:** Free tier available (no credit card), but requires a Pro subscription ($) for v2 API token. Free tier = limited test access only.
- **API key:** Required (generate from app.prodia.com/api; Pro subscription needed for v2 tokens)
- **Endpoint:** `https://api.prodia.com/v1/sd/generate` (v1) or v2 endpoint via Pro
- **Best models:**
  - SDXL variants
  - SD 1.5 fine-tuned (many anime/realistic models)
  - Flux Schnell
- **Rate limit:** Not publicly documented; very low latency (190ms claimed)
- **Pricing:** From $0.001/generation
- **How to sign up:** app.prodia.com → Sign Up → API Dashboard
- **Notes:** Extremely cheap at $0.001/image (SD1.5). Fast (~190ms per image claimed). Good for high-volume SD1.5/anime pipelines. The free tier is too restricted to be useful for batch work — use the paid tier at $0.001/image. At 5,000 images = $5 total. Good value.

---

## 16. GitHub Student Developer Pack
- **URL:** https://education.github.com/pack
- **Free tier:** Requires verified student status. Includes:
  - $100 Azure credit (Students 18+, via Azure for Students)
  - GitHub Copilot Pro free (coding AI)
  - Various partner credits (varies by year)
- **API key:** Azure API key for Azure AI Foundry image models
- **Relevant for image gen:** Azure AI Foundry hosts DALL-E 3 and Stable Diffusion models
- **Azure image gen endpoint:** `https://{resource}.openai.azure.com/openai/deployments/{deployment}/images/generations`
- **Rate limit:** Azure free tier: standard quota limits
- **How to sign up:** education.github.com/pack → Verify student status → Redeem Azure offer
- **Notes:** $100 Azure credit can be used for Azure OpenAI (DALL-E 3) or Azure AI inference. At DALL-E 3 pricing (~$0.04/image HD), $100 = ~2,500 images. Less competitive than Fireworks/Together for raw volume, but DALL-E 3 quality is very high. No image generation is included directly in the pack — you use the Azure credits for this. Only relevant if you're a student.

---

## 17. Luma Dream Machine
- **URL:** https://lumalabs.ai
- **Free tier:** ~30 generations/month free on web; watermarked; no commercial use on free tier
- **API key:** Required for developer API (paid)
- **Endpoint:** `https://api.lumalabs.ai/dream-machine/v1/generations`
- **Best capability:** Video generation (text-to-video, image-to-video); image generation is secondary
- **Pricing:** $0.32/million pixels for API
- **Rate limit:** Plan-based
- **How to sign up:** lumalabs.ai → Sign Up
- **Notes:** SKIP for this pipeline. Luma is primarily a video generation tool. Image generation is available but it's not their focus or strength. Free tier has commercial use restrictions and watermarks. Use for video scenes if needed, not static images.

---

## 18. Banana.dev
- **URL:** https://www.banana.dev (defunct)
- **Free tier:** N/A — PLATFORM SHUT DOWN March 31, 2024
- **Status:** DEAD. Do not use.
- **Notes:** Banana.dev permanently shut down in March 2024. The "Nano Banana" references in search results refer to Google's Gemini 2.5 Flash image model (unrelated). Alternatives: RunPod, Modal, Replicate for serverless GPU inference.

---

## 19. Seedance (ByteDance)
- **URL:** https://seed.bytedance.com / Dreamina: https://dreamina.capcut.com
- **Free tier:** 225 free daily tokens on Dreamina (web, ~1-2 video generations/day). BytePlus API: 2 million free tokens on signup.
- **API key:** Required (BytePlus account for API)
- **Endpoint:** `https://api.byteplus.com/api/v1/model_api` (ModelArk)
- **Best capability:** VIDEO generation (Seedance 2.0 — text-to-video); NOT an image generator
- **Rate limit:** Plan-based
- **How to sign up:** BytePlus developer account → ModelArk → Seedance API
- **Notes:** SKIP for static image pipeline. Seedance 2.0 is a video generation model, not an image generator. The API was delayed internationally due to copyright compliance issues (as of early 2026). Useful only if the pipeline needs video clips (character intros, etc.). Access via fal.ai at $X/second for serverless video generation.

---

## 20. WaveSpeed AI (Bonus — Not in Original List)
- **URL:** https://wavespeed.ai
- **Free tier:** Free credits on signup; no credit card required to start. No permanent free tier after credits.
- **API key:** Required
- **Endpoint:** REST API (OpenAI-compatible format)
- **Best models:** Full FLUX lineup (Pro, Dev, Schnell), SDXL, SD3.5, 600+ models
- **Rate limit:** 99.9% uptime SLA; no cold starts
- **Pricing:** $0.001–$0.08/image depending on model
- **How to sign up:** wavespeed.ai → Sign Up
- **Notes:** Newer platform (2025). Large model catalog (600+ vs fal.ai's ~50). Competitive pricing. Good as overflow capacity when other free tiers are exhausted. Specifically strong for image generation workloads (unlike Fireworks which is LLM-first).

---

## 21. OpenRouter (Bonus)
- **URL:** https://openrouter.ai
- **Free tier:** Some free models available (marked `:free` suffix); image models are not in the free category
- **API key:** Required
- **Endpoint:** `https://openrouter.ai/api/v1/images/generations`
- **Best image models:**
  - `black-forest-labs/flux-2-max`
  - `black-forest-labs/flux-2-klein:free` (if listed)
  - `google/gemini-2.5-flash-preview:thinking`
- **Rate limit:** Model-dependent
- **Pricing:** FLUX.2 Klein first megapixel: $0.014
- **Notes:** Primarily an LLM routing platform. Image gen was added in 2025/2026. Not the best choice for image pipelines but useful if you already use OpenRouter for LLM calls and want a unified API. Check for `:free` tagged image models.

---

## Cost Estimate: 5,000 Images

| Provider | Cost for 5,000 images | Notes |
|---|---|---|
| Together.ai FLUX.1-schnell-Free | **$0** | During 3-month promo |
| NVIDIA NIM | **$0** | Rate-limited; takes ~2hrs at 40RPM |
| Cloudflare Workers AI | **$0** | ~189/day free (26 days to complete) |
| Segmind (after $5 free) | ~$35 | Flux Schnell $0.008/image |
| Prodia | ~$5 | SD1.5 at $0.001/image |
| Fireworks.ai | ~$7 | FLUX Schnell $0.0014/image |
| fal.ai | ~$15 | FLUX Schnell $0.003/image |
| Replicate | ~$15 | FLUX Schnell $0.003/image |

**Recommended batch strategy:**
1. Exhaust Together.ai free (unlimited during promo) → bulk of the 5,000
2. NVIDIA NIM (40 RPM, nightly batch) → overflow
3. Cloudflare Workers AI (daily free drip, run 24/7) → ongoing
4. Fireworks.ai cheapest paid backup ($0.0014/image) → remainder

---

## Pipeline Integration Notes

### Together.ai (primary)
```python
import openai
client = openai.OpenAI(
    api_key="YOUR_TOGETHER_KEY",
    base_url="https://api.together.xyz/v1"
)
response = client.images.generate(
    model="black-forest-labs/FLUX.1-schnell-Free",
    prompt="...",
    n=1,
    width=1024,
    height=1024,
)
```

### NVIDIA NIM (secondary)
```python
client = openai.OpenAI(
    api_key="YOUR_NVIDIA_KEY",
    base_url="https://integrate.api.nvidia.com/v1"
)
response = client.images.generate(
    model="nvidia/flux.1-schnell",
    prompt="...",
)
```

### Cloudflare Workers AI (daily free drip)
```bash
curl -X POST \
  "https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell" \
  -H "Authorization: Bearer {CF_API_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "..."}'
```

---

_Last updated: 2026-05-03 | Next review: before NY AI Transparency Act deadline June 9, 2026_
