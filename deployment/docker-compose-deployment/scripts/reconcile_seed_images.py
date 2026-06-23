"""Seed-to-Image Reconciliation Script

Cross-references seed vehicle data against actual static image files.
Updates seed JSON, adds missing entries, and verifies file existence.
"""
import json, os

# --- Configuration ---
SEED_PATH = "seed/data/seed_byd_vehicles.json"
STATIC_DIR = "app/static/vehicles"

# Model-to-file mapping
# Key: (model_name, variant) -> filename
MODEL_TO_FILE = {
    # Menu/thumbnail images
    ("Atto 3", ""): "byd-atto3-blue.png",
    ("Atto 3", "long_range"): "byd-atto3-blue.png",
    ("Seal", ""): "byd-seal-blue.png",
    ("Seal", "performance"): "byd-seal-blue.png",
    ("Seal U", ""): "byd-seal6-silver.png",
    ("Seal U", "awd"): "byd-seal6-silver.png",
    ("Seal 06", ""): "byd-seal6-silver.png",
    ("Seal 06", "awd"): "byd-seal6-silver.png",
    ("Seal 6 Touring", ""): "byd-seal6-touring-black.png",
    ("Dolphin", ""): "byd-dolphin-silver.png",
    ("Dolphin", "extended"): "byd-dolphin-silver.png",
    ("Dolphin Mini", ""): "byd-dolphin-silver.png",
    ("Sealion 5", ""): "byd-sealion5-blue.png",
    ("Sealion 6", ""): "byd-sealion6-black.png",
    ("Sealion 7", ""): "byd-sealion7-blue.png",
    ("Sealion 8", ""): "byd-sealion8-blue.png",
    ("Shark", ""): "byd-shark6-black.png",
    ("Shark 6", ""): "byd-shark6-black.png",
    ("Atto 1", ""): "byd-atto1-silver.png",
    ("Atto 2", ""): "byd-atto2-silver.png",
}

def detect_variant(old_url):
    """Detect variant from old image_url filename."""
    fname = old_url.split("/")[-1] if old_url else ""
    if "long_range" in fname or "lr" in fname:
        return "long_range"
    elif "performance" in fname:
        return "performance"
    elif "awd" in fname:
        return "awd"
    elif "extended" in fname or "ext" in fname or "max" in fname:
        return "extended"
    elif "mini" in fname:
        return "mini"
    return ""

def reconcile(seed_path, static_dir):
    with open(seed_path) as f:
        seed_data = json.load(f)
    
    actual_files = set(os.listdir(static_dir))
    
    updated = 0
    nullified = 0
    
    for vehicle in seed_data["vehicles"]:
        model = vehicle["model"]
        variant = detect_variant(vehicle.get("image_url", ""))
        key = (model, variant)
        new_fname = MODEL_TO_FILE.get(key)
        
        if new_fname:
            vehicle["image_url"] = f"/static/vehicles/{new_fname}"
            updated += 1
        else:
            vehicle["image_url"] = None
            nullified += 1
    
    # Verify all referenced files exist
    for v in seed_data["vehicles"]:
        url = v.get("image_url")
        if url:
            fname = url.split("/")[-1]
            assert fname in actual_files, f"Missing file: {fname}"
    
    # Write updated seed
    with open(seed_path, "w") as f:
        json.dump(seed_data, f, indent=2)
    
    return updated, nullified

if __name__ == "__main__":
    updated, nullified = reconcile(SEED_PATH, STATIC_DIR)
    print(f"Updated: {updated}, Nullified: {nullified}")
    print(f"Total vehicles: {len(json.load(open(SEED_PATH))['vehicles']}")