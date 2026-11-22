import openvr

from pupilrig.vr import vr_event_name

HMD, OTHER = openvr.k_unTrackedDeviceIndex_Hmd, 3


def test_scene_visibility_events_are_named():
    assert vr_event_name(openvr.VREvent_DashboardActivated, 0) == "VREvent_DashboardActivated"
    assert vr_event_name(openvr.VREvent_InputFocusCaptured, 0) == "VREvent_InputFocusCaptured"
    assert vr_event_name(openvr.VREvent_InputFocusReleased, 0) == "VREvent_InputFocusReleased"


def test_proximity_events_only_for_the_hmd():
    started = openvr.VREvent_TrackedDeviceUserInteractionStarted
    assert vr_event_name(started, HMD) == "VREvent_TrackedDeviceUserInteractionStarted"
    assert vr_event_name(started, OTHER) is None


def test_other_events_ignored():
    assert vr_event_name(openvr.VREvent_MouseButtonUp, HMD) is None
