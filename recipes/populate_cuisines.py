from django.db import transaction
from recipes.models import Recipe

CUISINES = {
    "Nigerian": [1, 2],
    "Chinese": [3, 4, 20, 31, 32, 33],
    "Mexican": [5, 6, 18, 53, 65, 67, 71, 72],
    "French": [7, 24],
    "Italian": [8, 60, 61, 69, 70],
    "American": [9, 10, 11, 12, 13, 14, 15, 19, 22, 25, 26, 27, 28, 29, 30, 34, 35, 36, 37, 38, 39, 41, 44, 46, 47, 48, 49, 50, 54, 56, 58, 62, 63, 66, 73, 74, 75, 76, 77],
    "Southern American": [16, 55],
    "Korean": [23],
    "Greek": [40],
    "Japanese": [42, 43],
    "Vietnamese": [52],
    "Swedish": [68],
    "International": [17, 21, 45, 51, 57, 59, 64]
}

with transaction.atomic():
    for cuisine, ids in CUISINES.items():
        updated = Recipe.objects.filter(id__in=ids).update(cuisine=cuisine)
        print(f"{cuisine}: {updated} recipes")

print("Total recipes:", Recipe.objects.count())
print("Uncategorized:", Recipe.objects.filter(cuisine="").count())