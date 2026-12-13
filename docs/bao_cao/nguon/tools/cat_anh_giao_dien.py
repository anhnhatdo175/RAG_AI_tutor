"""Cắt phần khung Moodle lặp lại (thanh điều hướng, tên khóa, menu khóa) khỏi ảnh giao diện.

Ảnh gốc ở docs/chuong3/img/p3-06 giữ nguyên; bản cắt ghi vào docs/bao_cao/hinh với hậu tố _cat.jpg.
Ảnh đầu tiên của giáo viên (03) và của học sinh (09) giữ khung để thấy plugin nằm trong Moodle.
Dùng: python -I cat_anh_giao_dien.py
"""
from pathlib import Path

from PIL import Image, ImageChops

REPO = Path(__file__).resolve().parents[4]
SRC = REPO / "docs/chuong3/img/p3-06"
DST = REPO / "docs/bao_cao/hinh"
TOP = 212          # dưới menu khóa học, trên tiêu đề "Gia sư AI"
PAD = 10           # lề giữ lại dưới nội dung
NAMES = ["05-teacher-round-result", "06-teacher-review-queue", "07-teacher-edit",
         "10-learner-task-hint", "11-learner-result", "12-learner-socratic",
         "13-learner-profile", "14-learner-new-profile", "15-teacher-class-overview"]


def main():
    for n in NAMES:
        im = Image.open(SRC / f"{n}.jpg").convert("RGB")
        bg = Image.new("RGB", im.size, im.getpixel((1, im.height - 2)))
        mask = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > 20 else 0)
        bottom = min(im.height, mask.getbbox()[3] + PAD)
        out = im.crop((0, TOP, im.width, bottom))
        out.save(DST / f"{n}_cat.jpg", quality=92)
        print(f"{n}: {im.size} -> {out.size}")


if __name__ == "__main__":
    main()
