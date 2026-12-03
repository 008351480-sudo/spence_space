import os
import re
import shutil

import cv2
import numpy as np
import pytesseract


# Find the Tesseract executable.
tesseract_path = (
    os.environ.get("TESSERACT_CMD")
    or shutil.which("tesseract")
)

# Check the usual Windows installation location.
if not tesseract_path:
    windows_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

    if os.path.isfile(windows_path):
        tesseract_path = windows_path

if tesseract_path:
    pytesseract.pytesseract.tesseract_cmd = tesseract_path


def process_receipt(image_bytes):
    """Process a captured receipt image and extract its text and items."""

    # Convert uploaded image bytes into an OpenCV image.
    image_array = np.frombuffer(image_bytes, dtype=np.uint8)
    frame = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if frame is None:
        raise ValueError("Unable to read the receipt image.")

    # Original image-processing logic from the prototype.
    gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    resized_frame = cv2.resize(
        gray_frame,
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_CUBIC
    )

    clahe = cv2.createCLAHE(
        clipLimit=2.0,
        tileGridSize=(8, 8)
    )

    enhanced_frame = clahe.apply(resized_frame)

    # Extract text using Tesseract.
    text = pytesseract.image_to_string(
        enhanced_frame,
        lang="eng",
        config="--oem 3 --psm 6"
    )

    clean_text = text.replace("\x0c", "").strip()

    # Original receipt item recognition pattern.
    price_pattern = re.compile(
        r'^\s*[^0-9]*(\d{9})\.?\s+(.+?)\s+([A-Z]{2})\s+\$?(\d+\.\d{2})$'
    )

    extracted_items = []

    for line in clean_text.split("\n"):
        match = price_pattern.match(line.strip())

        if match:
            item_id = match.group(1)
            item_name = match.group(2).strip()
            item_code = match.group(3)
            price = match.group(4).replace(",", ".")

            if not any(
                word in item_name.upper()
                for word in ["TOTAL", "SUBTOTAL", "TAX", "CASH"]
            ):
                extracted_items.append({
                    "id": item_id,
                    "name": item_name,
                    "code": item_code,
                    "price": price,
                })

    return {
        "text": clean_text,
        "items": extracted_items,
    }