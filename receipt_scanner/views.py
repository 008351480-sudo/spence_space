from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .ocr import process_receipt


def receipt_scanner(request):
    """Displays the receipt scanner webpage."""
    return render(request, "receipt_scanner/receipt_scanner.html")


@require_POST
def process_receipt_view(request):
    """Receives a captured receipt image and sends it to the OCR processor."""

    image_file = request.FILES.get("image")

    if not image_file:
        return JsonResponse(
            {"error": "No receipt image was provided."},
            status=400
        )

    if not image_file.content_type or not image_file.content_type.startswith("image/"):
        return JsonResponse(
            {"error": "The uploaded file must be an image."},
            status=400
        )

    if image_file.size > 10 * 1024 * 1024:
        return JsonResponse(
            {"error": "The image must be smaller than 10 MB."},
            status=400
        )

    try:
        result = process_receipt(image_file.read())

    except ValueError as error:
        return JsonResponse(
            {"error": str(error)},
            status=400
        )

    except Exception:
        return JsonResponse(
            {"error": "Receipt processing failed. Check the Django server output."},
            status=500
        )

    return JsonResponse(result)