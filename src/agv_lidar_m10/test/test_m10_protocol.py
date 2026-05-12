import math

from agv_lidar_m10.m10_protocol import M10Point, update_scan_ranges


def finite_indices(ranges):
    return [i for i, value in enumerate(ranges) if math.isfinite(value)]


def test_can_mirror_m10_clockwise_angles_into_ros_laserscan_frame():
    ranges = [math.inf] * 360

    update_scan_ranges(
        ranges,
        (M10Point(angle_rad=math.radians(90.0), range_m=1.0),),
        angle_min=-math.pi,
        angle_increment=(2.0 * math.pi) / 360.0,
        range_min=0.05,
        range_max=12.0,
        mirror_angles=True,
    )

    assert finite_indices(ranges) == [90]
    assert ranges[90] == 1.0


def test_angle_offset_is_applied_after_mirroring():
    ranges = [math.inf] * 360

    update_scan_ranges(
        ranges,
        (M10Point(angle_rad=math.radians(90.0), range_m=1.0),),
        angle_min=-math.pi,
        angle_increment=(2.0 * math.pi) / 360.0,
        range_min=0.05,
        range_max=12.0,
        mirror_angles=True,
        angle_offset_rad=math.radians(10.0),
    )

    assert finite_indices(ranges) == [100]
