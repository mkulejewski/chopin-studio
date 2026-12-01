"""Conservative deskew and staff line estimates in processed-image coordinates."""

import numpy as np
from PIL import Image


def deskew(image):
    sample = image.copy()
    sample.thumbnail((900, 900))

    def strength(angle):
        raster = np.asarray(
            sample.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=255)
        )
        return float(np.square(np.diff((raster < 155).mean(axis=1))).sum())

    straight = strength(0)
    candidates = [(strength(angle), angle) for angle in np.arange(-2, 2.01, 0.25)]
    value, angle = max(candidates)
    if value < straight * 1.15 or value == 0:
        return image, 0
    return image.rotate(
        float(angle), resample=Image.Resampling.BICUBIC, fillcolor=255
    ), float(angle)


def staff_regions(image):
    projection = (np.asarray(image) < 155).mean(axis=1)
    active = np.where(
        projection > max(0.12, float(np.quantile(projection, 0.94)) * 0.75)
    )[0]
    runs = np.split(active, np.where(np.diff(active) > 1)[0] + 1)
    lines = [float(g.mean()) for g in runs if len(g)]
    regions = []
    index = 0
    while index + 5 <= len(lines):
        group = lines[index : index + 5]
        spacing = np.diff(group)
        gap = float(np.median(spacing))
        if 2 <= gap <= 75 and max(abs(spacing - gap)) <= max(1, gap * 0.18):
            regions.append(
                {"top": group[0], "bottom": group[-1], "interline_pixels": gap}
            )
            index += 5
        else:
            index += 1
    return regions
