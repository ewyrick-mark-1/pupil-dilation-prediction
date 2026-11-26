import numpy as np

from pupilrig.frames import eye_image, white_image


def test_background_is_uniform_gray_with_dark_dot_at_center():
    img = eye_image(200, 200, (-1.0, 1.0, -1.0, 1.0), gray=128, dot_level=0, dot_radius_deg=5)
    assert img.shape == (200, 200, 3) and img.dtype == np.uint8
    assert (img[100, 100] == 0).all()
    assert (img[0, 0] == 128).all() and (img[199, 199] == 128).all()
    # radius = tan(5 deg) / 2 * 200 ~= 8.7 px
    assert (img[100, 107] == 0).all() and (img[100, 111] == 128).all()


def test_dot_follows_asymmetric_projection():
    # straight ahead is 60% across (-l / (r - l) = 1.2 / 2.0) and 75% down
    # (b / (b - t) = 1.5 / 2.0): OpenVR's top/bottom are effectively swapped
    # (checked by eye on the Beyond 2e: only this convention fuses)
    img = eye_image(200, 200, (-1.2, 0.8, -0.5, 1.5), gray=128, dot_level=0, dot_radius_deg=3)
    assert (img[150, 120] == 0).all()
    assert (img[50, 120] == 128).all()
    assert (img[100, 100] == 128).all()


def test_no_dot_when_radius_zero():
    img = eye_image(50, 40, (-1, 1, -1, 1), gray=90, dot_level=0, dot_radius_deg=0)
    assert (img == 90).all() and img.shape == (40, 50, 3)


def test_white():
    img = white_image(30, 20)
    assert img.shape == (20, 30, 3) and (img == 255).all()
