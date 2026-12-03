import logging

from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from PIL import Image
from pytesseract import TesseractNotFoundError

from .ocr import process_receipt

logger = logging.getLogger(__name__)


@login_required
def receipt_scanner(request):
    return render(
        request,
        "receipt_scanner/receipt_scanner.html"
    )


@login_required
@require_POST
def process_receipt_view(request):
    image_file = request.FILES.get("image")

    if not image_file:
        return JsonResponse(
            {"error": "No receipt image was provided."},
            status=400
        )

    if image_file.size > 10 * 1024 * 1024:
        return JsonResponse(
            {"error": "The image must not exceed 10 MB."},
            status=400
        )

    try:
        with Image.open(image_file) as image:
            if image.width * image.height > 20000000:
                return JsonResponse(
                    {"error": "The image resolution is too large."},
                    status=400
                )

            image.verify()

        image_file.seek(0)

    except Exception:
        return JsonResponse(
            {"error": "Please provide a valid receipt image."},
            status=400
        )

    try:
        result = process_receipt(image_file.read())

    except TesseractNotFoundError:
        return JsonResponse(
            {"error": "The OCR engine is unavailable."},
            status=503
        )

    except ValueError as error:
        return JsonResponse(
            {"error": str(error)},
            status=400
        )

    except Exception:
        logger.exception("Receipt processing failed.")

        return JsonResponse(
            {"error": "Receipt processing failed. Please try again."},
            status=500
        )

    return JsonResponse(result)