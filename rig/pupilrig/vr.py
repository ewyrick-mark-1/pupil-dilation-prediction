"""SteamVR scene (gray field + fixation dot, white flashes), the start panel overlay,
controller buttons and haptics. Hardware-bound: checked with `python -m pupilrig.vr`.
"""
import tempfile
import time
from pathlib import Path

import glfw
import numpy as np
import openvr
from OpenGL import GL

from .buttons import bits
from .frames import eye_image, white_image
from .selector import render_message

EYES = (openvr.Eye_Left, openvr.Eye_Right)
PANEL_WIDTH_M = 1.2
PANEL_DISTANCE_M = 1.5
HAPTIC_US = 3000


def _event_names(names):
    """{event type: name} for the names this openvr build defines (e.g. SceneFocus* is absent in 2.12)."""
    return {getattr(openvr, n): n for n in names if hasattr(openvr, n)}


# Events that mean the rig's scene may not be what the participant sees.
_EVENT_NAMES = _event_names((
    "VREvent_DashboardActivated", "VREvent_DashboardDeactivated",
    "VREvent_InputFocusCaptured", "VREvent_InputFocusReleased",
    "VREvent_SceneFocusLost", "VREvent_SceneFocusGained"))
# Headset proximity sensor: worn / removed. Only counted for the HMD itself.
_HMD_EVENT_NAMES = _event_names((
    "VREvent_TrackedDeviceUserInteractionStarted", "VREvent_TrackedDeviceUserInteractionEnded"))


def vr_event_name(event_type, device_index):
    """Name of an event worth logging, else None."""
    if event_type in _EVENT_NAMES:
        return _EVENT_NAMES[event_type]
    if event_type in _HMD_EVENT_NAMES and device_index == openvr.k_unTrackedDeviceIndex_Hmd:
        return _HMD_EVENT_NAMES[event_type]
    return None


class VRUnavailable(Exception):
    pass


def _texture(rgb):
    h, w, _ = rgb.shape
    tex = GL.glGenTextures(1)
    GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
    GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
    # OpenGL rows start at the bottom; frames are built top-down.
    GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA8, w, h, 0, GL.GL_RGB, GL.GL_UNSIGNED_BYTE,
                    np.ascontiguousarray(np.flipud(rgb)))
    return int(tex)


class VR:
    def __init__(self, cfg):
        self.cfg = cfg
        if not glfw.init():
            raise VRUnavailable("could not initialise GLFW")
        self.window = glfw.create_window(480, 120, "Pupil rig - Esc stops the session", None, None)
        if not self.window:
            glfw.terminate()
            raise VRUnavailable("could not open the desktop window")
        glfw.make_context_current(self.window)
        try:
            self.system = openvr.init(openvr.VRApplication_Scene)
        except openvr.OpenVRError as e:
            glfw.terminate()
            raise VRUnavailable(f"SteamVR not available: {e}") from e
        self.compositor = openvr.VRCompositor()
        self.overlay = openvr.VROverlay()

        w, h = self.system.getRecommendedRenderTargetSize()
        self._textures = {}
        for eye in EYES:
            proj = self.system.getProjectionRaw(eye)
            self._textures["gray", eye] = _texture(
                eye_image(w, h, proj, cfg.gray_level, cfg.dot_level, cfg.dot_radius_deg))
            self._textures["white", eye] = _texture(white_image(w, h))
        self.mode = "gray"
        self._bounds = openvr.VRTextureBounds_t()
        self._bounds.uMin, self._bounds.vMin = 0.0, 0.0
        self._bounds.uMax, self._bounds.vMax = 1.0, 1.0
        self._poses = (openvr.TrackedDevicePose_t * openvr.k_unMaxTrackedDeviceCount)()

        self._panel = self.overlay.createOverlay("pupilrig.panel", "Pupil rig")
        self.overlay.setOverlayWidthInMeters(self._panel, PANEL_WIDTH_M)
        self.overlay.setOverlayInputMethod(self._panel, openvr.VROverlayInputMethod_Mouse)
        self.overlay.setOverlayFlag(self._panel, openvr.VROverlayFlags_MakeOverlaysInteractiveIfVisible, True)
        m = openvr.HmdMatrix34_t()
        m.m[0][0] = m.m[1][1] = m.m[2][2] = 1.0
        m.m[2][3] = -PANEL_DISTANCE_M
        self.overlay.setOverlayTransformTrackedDeviceRelative(self._panel, openvr.k_unTrackedDeviceIndex_Hmd, m)
        self._panel_png = Path(tempfile.gettempdir()) / "pupilrig_panel.png"
        self._panel_h = 0
        self._esc_down = False

    # -- session collaborator --------------------------------------------------
    def set_mode(self, mode):
        if mode == "saved":
            self.mode = "gray"
            self.show_panel(render_message("Session saved. Hold left B or press Esc to exit."))
        else:
            self.mode = mode

    def haptic(self):
        idx = self._hand_index("right")
        if idx is not None:
            self.system.triggerHapticPulse(idx, 0, HAPTIC_US)

    # -- panel ----------------------------------------------------------------
    def show_panel(self, image):
        image.save(self._panel_png)
        self._panel_h = image.height
        scale = openvr.HmdVector2_t()
        scale.v[0], scale.v[1] = image.width, image.height
        self.overlay.setOverlayMouseScale(self._panel, scale)
        self.overlay.setOverlayFromFile(self._panel, str(self._panel_png))
        self.overlay.showOverlay(self._panel)

    def hide_panel(self):
        self.overlay.hideOverlay(self._panel)

    # -- per frame ------------------------------------------------------------
    def frame(self):
        """Submit one frame. Returns None on success, or the compositor error as a string
        (e.g. DoNotHaveFocus while the SteamVR dashboard is open). Transient errors must not
        crash the app; real VR loss is detected via VREvent_Quit in poll()."""
        try:
            self.compositor.waitGetPoses(self._poses, None)
            for eye in EYES:
                tex = openvr.Texture_t()
                tex.handle = self._textures[self.mode, eye]
                tex.eType = openvr.TextureType_OpenGL
                tex.eColorSpace = openvr.ColorSpace_Gamma
                self.compositor.submit(eye, tex, self._bounds)
            GL.glFlush()
        except openvr.error_code.CompositorError as e:
            time.sleep(0.01)   # don't busy-spin on a persistent failure
            return str(e)
        finally:
            glfw.poll_events()
        return None

    def display_timing(self):
        """HMD display frequency (Hz) and seconds from vsync to photons; None where unreadable."""
        out = {}
        for key, prop in (("display_frequency_hz", openvr.Prop_DisplayFrequency_Float),
                          ("seconds_from_vsync_to_photons", openvr.Prop_SecondsFromVsyncToPhotons_Float)):
            try:
                out[key] = float(self.system.getFloatTrackedDeviceProperty(openvr.k_unTrackedDeviceIndex_Hmd, prop))
            except Exception:
                out[key] = None
        return out

    def poll(self):
        out = []
        ev = openvr.VREvent_t()
        while self.system.pollNextEvent(ev):
            if ev.eventType == openvr.VREvent_Quit:
                self.system.acknowledgeQuit_Exiting()
                out.append(("quit",))
            else:
                name = vr_event_name(ev.eventType, ev.trackedDeviceIndex)
                if name:
                    out.append(("vr_event", name))
        while True:
            # pyopenvr returns (has_event, event), not a bare bool
            has_event, ev = self.overlay.pollNextOverlayEvent(self._panel, ev)
            if not has_event:
                break
            if ev.eventType == openvr.VREvent_MouseButtonUp:
                x, y = ev.data.mouse.x, ev.data.mouse.y
                if self.cfg.panel_flip_y:
                    y = self._panel_h - y
                out.append(("click", x, y))
        return out

    def pressed(self, hand):
        idx = self._hand_index(hand)
        if idx is None:
            return 0
        ok, state = self.system.getControllerState(idx)
        return state.ulButtonPressed if ok else 0

    def esc_pressed(self):
        down = glfw.get_key(self.window, glfw.KEY_ESCAPE) == glfw.PRESS
        edge = down and not self._esc_down
        self._esc_down = down
        return edge

    def runtime_version(self):
        try:
            return str(self.system.getRuntimeVersion())
        except Exception:
            return "unknown"

    def shutdown(self):
        try:
            openvr.shutdown()
        finally:
            glfw.terminate()

    def _hand_index(self, hand):
        role = (openvr.TrackedControllerRole_LeftHand if hand == "left"
                else openvr.TrackedControllerRole_RightHand)
        idx = self.system.getTrackedDeviceIndexForControllerRole(role)
        return None if idx == openvr.k_unTrackedDeviceIndexInvalid else idx


def _demo():
    """Hardware check: gray + dot, a white flash every 5 s, the start panel, button bits, haptics."""
    from .config import Config
    from .selector import Selector

    cfg = Config()
    vr = VR(cfg)
    sel = Selector(["example_a.wav", "example_b.mp3"])
    vr.show_panel(sel.render())
    prev = {"left": 0, "right": 0}
    t0 = time.monotonic()
    print("Click the panel with the laser; press controller buttons; Esc in the desktop window quits.")
    try:
        while not vr.esc_pressed():
            for ev in vr.poll():
                print(ev)
                if ev[0] == "quit":
                    return
                if ev[0] == "click":
                    if sel.click(ev[1], ev[2]):
                        print("  -> Start pressed")
                    vr.show_panel(sel.render())
            for hand in prev:
                mask = vr.pressed(hand)
                if mask != prev[hand]:
                    print(f"{hand} buttons down: {bits(mask)}")
                    bit = 1 << cfg.mw_button_bit
                    if hand == "right" and mask & bit and not prev[hand] & bit:
                        vr.haptic()
                    prev[hand] = mask
            vr.set_mode("white" if (time.monotonic() - t0) % 5 < 0.2 else "gray")
            vr.frame()
    finally:
        vr.shutdown()


if __name__ == "__main__":
    _demo()
