import pytesseract
import re
import cv2
import tkinter as tk
from tkinter import ttk, messagebox
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

vidcap = cv2.VideoCapture(0)

if not vidcap.isOpened():
    print("Error: Could not open webcam.")
    exit()

print("Position receipt in front of the camera.")
print("Press SPACE to capture.")
print("Press ESC to exit.")


captured_frame = None
capture_saved = False
while True:
    success, frame = vidcap.read()
    if not success:
        print("Error: Could not read frame from webcam.")
        break

    cv2.imshow("Reciept Camera - Press SPACE", frame)

    key = cv2.waitKey(1) & 0xFF
    if key == 32:  # Space bar to capture
        captured_frame = frame.copy()
        capture_saved = cv2.imwrite("captured_image.jpg", captured_frame)
        print("Receipt captured.")
        break
    elif key == 27:  # ESC key to exit
        print("Exiting...")
        break 
vidcap.release()
cv2.destroyAllWindows()
if captured_frame is None:
    print("No image captured; exiting.")
    raise SystemExit(0)
if not capture_saved:
    raise OSError("Could not save captured_image.jpg.")

frame = captured_frame
cv2.imshow("Captured Image", captured_frame)
wait_key = cv2.waitKey(0)  # Wait for a key press to close the window
                                   # add function to increase contrast and brightness of the image to improve OCR accuracy
gray_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) ##coverts the image to grayscale to improve OCR accuracy

resized_frame = cv2.resize(gray_frame, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC) ##resizes the image to improve OCR accuracy

clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)) ## increases contrast to improve OCR accuracy
enhanced_frame = clahe.apply(resized_frame)

    ##_, threshold_frame = cv2.threshold(enhanced_frame, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU) ## applies thresholding to improve OCR accuracy

        

text=pytesseract.image_to_string(enhanced_frame, lang='eng', config='--oem 3 --psm 6')
clean_text = text.replace("\x0c", "").strip()
print("Extracted Text:")
if clean_text.strip():

    print(clean_text)
else:
    print("No text found in the image.")


def parse_receipt_items(receipt_text):
    amount_pattern = re.compile(
        r"(?<!\d)(?:"
        r"\$\s*(?P<currency_dollars>\d{1,5})"
        r"(?:[.,]\s*(?P<currency_cents>\d{2})"
        r"|\s+(?P<currency_spaced_cents>\d{2}))"
        r"|(?<!\$)(?P<bare_dollars>\d{1,5})[.,](?P<bare_cents>\d{2})"
        r")(?!\d)"
    )
    quantity_pattern = re.compile(
        r"^(?P<item_name>.*?)\s+(?P<quantity>\d+)\s*@\s*"
        r"\$?(?P<unit_price>\d+[.,]\d{2})",
        re.IGNORECASE,
    )
    metadata_pattern = re.compile(
        r"\b(?:SUBTOTAL|SICTAL|TOTAL|TAX|CRV|REDE[A-Z]*|CHANGE|CASH)\b",
        re.IGNORECASE,
    )
    items = []
    item_indexes = {}

    for line in receipt_text.splitlines():
        line = " ".join(line.split())
        if not line:
            continue

        amounts = list(amount_pattern.finditer(line))
        quantity_match = quantity_pattern.search(line)
        if quantity_match:
            item_name = quantity_match.group("item_name").strip(" -:$")
            quantity = int(quantity_match.group("quantity"))
            total_matches = [
                amount for amount in amounts
                if amount.start() >= quantity_match.end()
            ]
            if total_matches:
                amount_match = total_matches[-1]
                dollars = (
                    amount_match.group("currency_dollars")
                    or amount_match.group("bare_dollars")
                )
                cents = (
                    amount_match.group("currency_cents")
                    or amount_match.group("currency_spaced_cents")
                    or amount_match.group("bare_cents")
                )
                price = float(f"{int(dollars)}.{cents}")
            else:
                price = quantity * float(
                    quantity_match.group("unit_price").replace(",", ".")
                )
        else:
            if not amounts:
                continue
            amount_match = amounts[-1]
            item_name = line[:amount_match.start()].strip(" -:$")
            dollars = (
                amount_match.group("currency_dollars")
                or amount_match.group("bare_dollars")
            )
            cents = (
                amount_match.group("currency_cents")
                or amount_match.group("currency_spaced_cents")
                or amount_match.group("bare_cents")
            )
            quantity = 1
            price = float(f"{int(dollars)}.{cents}")

        if (
            not item_name
            or metadata_pattern.search(item_name)
            or price == 0
        ):
            continue

        item_key = item_name.casefold()
        if item_key in item_indexes:
            existing_item = items[item_indexes[item_key]]
            existing_item["quantity"] += quantity
            existing_item["price"] = round(existing_item["price"] + price, 2)
        else:
            item_indexes[item_key] = len(items)
            items.append({
                "item_name": item_name,
                "quantity": quantity,
                "price": round(price, 2),
            })

    return items

##Begin Receipt verification and parsing

def review_receipt(items):

    root = tk.Tk()
    root.title("Verify Extracted Products")
    root.geometry("750x450")

    tk.Label(
        root,
        text="Review Extracted Receipt Items",
        font=("Arial", 16, "bold")
    ).pack(pady=10)

    tk.Label(
        root,
        text="Check and correct the information before confirming."
    ).pack(pady=5)

    columns = ("item_name", "quantity", "price")

    tree = ttk.Treeview(
        root,
        columns=columns,
        show="headings",
        height=12
    )

    tree.heading("item_name", text="Product Name")
    tree.heading("quantity", text="Quantity")
    tree.heading("price", text="Price ($)")

    tree.column("item_name", width=350)
    tree.column("quantity", width=120)
    tree.column("price", width=150)

    tree.pack(padx=15, pady=10, fill="both", expand=True)

    for index, item in enumerate(items):
        tree.insert(
            "",
            "end",
            iid=str(index),
            values=(
                item["item_name"],
                item["quantity"],
                f'{item["price"]:.2f}'
            )
        )

    def edit_item():

        selected = tree.selection()

        if not selected:
            messagebox.showwarning(
                "Selection Required",
                "Please select a product to edit."
            )
            return

        item_id = selected[0]
        values = tree.item(item_id, "values")

        edit_window = tk.Toplevel(root)
        edit_window.title("Edit Product")
        edit_window.geometry("350x250")

        fields = ["Product Name", "Quantity", "Price"]
        entries = []

        for index, field in enumerate(fields):

            tk.Label(
                edit_window,
                text=field
            ).pack(pady=3)

            entry = tk.Entry(edit_window, width=30)
            entry.pack()

            entry.insert(0, values[index])
            entries.append(entry)

        def save_changes():

            try:
                name = entries[0].get().strip()
                quantity = int(entries[1].get())
                price = float(entries[2].get())

                if not name or quantity <= 0 or price < 0:
                    raise ValueError

                tree.item(
                    item_id,
                    values=(name, quantity, f"{price:.2f}")
                )

                edit_window.destroy()

            except ValueError:
                messagebox.showerror(
                    "Invalid Information",
                    "Enter a product name, positive quantity, "
                    "and valid non-negative price."
                )

        tk.Button(
            edit_window,
            text="Save Changes",
            command=save_changes
        ).pack(pady=15)

    def delete_item():

        selected = tree.selection()

        if selected:
            tree.delete(selected[0])

    def confirm_items():

        verified_items = []

        for row in tree.get_children():

            name, quantity, price = tree.item(row, "values")

            try:
                quantity = int(quantity)
                price = float(price)

                if not name.strip() or quantity <= 0 or price < 0:
                    raise ValueError

            except ValueError:
                messagebox.showerror(
                    "Invalid Information",
                    "One or more products contain invalid information."
                )
                return

            verified_items.append({
                "item_name": name.strip(),
                "quantity": quantity,
                "price": price
            })

        if not verified_items:
            messagebox.showwarning(
                "No Products",
                "There are no products to confirm."
            )
            return

        root.verified_items = verified_items
        root.destroy()

    button_frame = tk.Frame(root)
    button_frame.pack(pady=10)

    tk.Button(
        button_frame,
        text="Edit Selected",
        command=edit_item
    ).pack(side="left", padx=5)

    tk.Button(
        button_frame,
        text="Delete Selected",
        command=delete_item
    ).pack(side="left", padx=5)

    tk.Button(
        button_frame,
        text="Confirm Products",
        command=confirm_items
    ).pack(side="left", padx=5)

    root.mainloop()

    return getattr(root, "verified_items", None)


print("--- Extracted Receipt Items ---")

receipt_items = parse_receipt_items(clean_text)

if receipt_items:

    verified_items = review_receipt(receipt_items)

    if verified_items is not None:

        print("\n--- Verified Products ---")

        for item in verified_items:
            print(item)

        print("\nProducts successfully verified.")

    else:
        print("Review cancelled. No products confirmed.")

else:
    print("No receipt items with readable prices were recognized. Please ensure the receipt is clear and try again.")
