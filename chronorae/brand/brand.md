# Chronorae brand identity

Overview picture: `brand_sheet.png`

## Idea

- **Open ring:** a time dial that also reads as the letter C.
- **Monument:** the subject of the story.
- **Sun in the opening:** the moment being examined.
- **Tagline:** "Follow the evidence through time"

## Upload to YouTube

| Where | File | Size |
|---|---|---|
| Picture | `icon/icon_800.png` | 800x800, shown as a circle |
| Banner | `banner/banner_2560x1440.png` | 2560x1440, under 6 MB |
| Video watermark | `watermark/watermark_150.png` | 150x150, under 1 MB |

The banner's name and tagline sit inside the central safe area, so they stay visible on phones.
The monuments show on desktop and TV; the route and compass roses show on TV only.
`banner/safe_area_check.jpg` shows the crop areas (reference only, do not upload).

## Other files

| Use | Files |
|---|---|
| Light version of the icon | `icon/icon_light_800.png`, `icon/icon_light.svg` |
| Large and vector icon | `icon/icon_2048.png`, `icon/icon.svg` |
| One-colour mark, transparent | `icon/mark_cream_transparent.png`, `icon/mark_ink_transparent.png` and matching SVGs |
| Logo with name, side by side | `logo/lockup_horizontal_on_dark` and `_on_light` (PNG and SVG) |
| Logo with name, stacked | `logo/lockup_stacked_on_dark` and `_on_light` (PNG and SVG) |

`on_dark` and `on_light` files are transparent and are named for the background they go on.
Text in the SVG files is converted to outlines, so no font install is needed.

## Colour

| Name | Hex | Main use |
|---|---|---|
| Night Umber | #180F09 | Backgrounds, text on light |
| Clay | #3A2214 | Background glow, secondary text |
| Terracotta | #B64A26 | Labels, routes, shaded face |
| Sun Amber | #FFB730 | Ring, highlighted names and dates |
| Old Gold | #C99E54 | Rules, frames, map linework |
| Parchment | #EAD5AA | Light backgrounds, maps |
| Linen | #FFF4DE | Text on dark, cards |
| Nile | #347080 | Water and a cool accent |

Do not set small Sun Amber or Old Gold text on light backgrounds; contrast is too low.

## Type

- **Cinzel Bold:** name, titles, date cards. Short lines only; it has no true lowercase.
- **Source Sans 3 SemiBold:** tagline, labels, descriptions.

Both are in `fonts/` under the SIL Open Font License 1.1 (licence files included).

## Logo rules

- Keep clear space around the logo of at least the width of the sun dot.
- Below 200 px, use the mark without the dial ticks (the watermark file already does).
- Do not stretch, rotate, add outlines or recolour parts individually.
- Use the mark alone when the space is under about 600 px wide.

## Licences and originality

All artwork (mark, lockups, banner linework, monuments, routes) is drawn by `src/brand.py`;
no photos, stock art or third-party graphics are used. The name and mark have not been
checked for trademark conflicts.

## Rebuild

`python src/brand.py` (needs pillow, numpy and fonttools).
