"""Gera o ícone limpo `assets/icon.ico` para o N29 FPS Monitor usando Pillow."""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def generate_icon(output_path: Path) -> None:
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Fundo arredondado escuro com borda verde neon sutil
    margin = 12
    draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=48,
        fill=(18, 22, 28, 255),
        outline=(0, 230, 130, 255),
        width=8,
    )

    # Barras de desempenho minimalistas no topo
    bar_colors = [(0, 230, 130, 255), (0, 200, 255, 255), (0, 230, 130, 255)]
    bar_heights = [36, 56, 44]
    bar_w = 18
    gap = 10
    start_x = (size - (3 * bar_w + 2 * gap)) // 2
    base_y = 92
    for idx, (h, color) in enumerate(zip(bar_heights, bar_colors)):
        x0 = start_x + idx * (bar_w + gap)
        draw.rounded_rectangle([x0, base_y - h, x0 + bar_w, base_y], radius=5, fill=color)

    # Texto "N29" centralizado na parte inferior
    font = None
    for font_name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            font = ImageFont.truetype(font_name, 76)
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default()

    text = "N29"
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    tx = (size - text_w) // 2 - bbox[0]
    ty = 116 + (90 - text_h) // 2 - bbox[1]
    draw.text((tx, ty), text, font=font, fill=(245, 250, 255, 255))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(
        output_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


if __name__ == "__main__":
    icon_file = Path(__file__).resolve().parent / "icon.ico"
    generate_icon(icon_file)
    print(f"Icone gerado em: {icon_file}")
