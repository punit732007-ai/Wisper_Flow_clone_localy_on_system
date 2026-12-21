from PIL import Image, ImageDraw


def mark(size=256):
    image = Image.new("RGBA", (256, 256))
    pen = ImageDraw.Draw(image)
    pen.rounded_rectangle((4, 4, 251, 251), 62, fill="#161d2e")
    for index, height in enumerate((28, 59, 85, 47, 25)):
        x = 42 + 37 * index
        pen.rounded_rectangle((x, 128-height, x+23, 128+height), 12,
                              fill=("#89a9ff", "#80cdec", "#75ebcb", "#80dccf", "#8cbbff")[index])
    return image.resize((size, size), Image.Resampling.LANCZOS)
