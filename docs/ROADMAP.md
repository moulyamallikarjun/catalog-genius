# Execution roadmap

## Remaining 24-hour sprint (priority order)
| Hours | Owner | Task |
|---|---|---|
| 0-4 | Moulya | Swap in rembg/BiRefNet; SDXL/FLUX inpaint for lifestyle scene (keep product alpha pasted on top, fidelity gate unchanged) |
| 0-6 | Lochana | Detector: collect ~2k real vs generated product images, fit logistic calibration on the current signals, then CLIP-head if time; report held-out accuracy honestly |
| 4-10 | Naviya | LLM vision listing with fixed JSON schema and "only seller facts" prompt; translate HI/KN; Flipkart/Amazon rule checks |
| 6-12 | Pallavi | Shopify dev store push via Admin API, WooCommerce REST push; batch upload (CSV of photos) |
| 12-18 | All | Timing: parallelise image + text jobs, target <60 s; cache; error states |
| 18-22 | All | Metrics slide: fidelity pass rate, detector accuracy/ECE, latency |
| 22-24 | All | Dry-run demo, record backup video |

## After the hackathon
- Month 1: pilot with 10 Shopify sellers; measure cost per listing and time saved.
- Month 2-3: subscription + batch; agency API; marketplace trust-team dashboard.
- Scale: queue (Redis/RQ) + GPU workers, object storage, per-tenant keys, held-out generator tests each release.

## Revenue
Free trial (3 listings) -> pay-per-listing -> monthly batch plan -> API plan. Price below one pro product photo; cost per listing to be measured in pilot.
