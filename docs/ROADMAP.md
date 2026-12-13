# Execution roadmap

## Remaining 24-hour sprint

 Swap in rembg/BiRefNet; SDXL/FLUX inpaint for lifestyle scene (keep product alpha pasted on top, fidelity gate unchanged) 
 
 Detector: collect ~2k real vs generated product images, fit logistic calibration on the current signals, then CLIP-head if time; report held-out accuracy honestly 
 
 LLM vision listing with fixed JSON schema and "only seller facts" prompt; translate HI/KN; Flipkart/Amazon rule checks 
 Shopify dev store push via Admin API, WooCommerce REST push; batch upload (CSV of photos) 
 
 Timing: parallelise image + text jobs, target <60 s; cache; error states 
 
 Metrics slide: fidelity pass rate, detector accuracy/ECE, latency 
 
 Dry-run demo, record backup video 



## Revenue
Free trial (3 listings) -> pay-per-listing -> monthly batch plan -> API plan. Price below one pro product photo; cost per listing to be measured in pilot.
