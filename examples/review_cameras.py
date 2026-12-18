"""在物体模式选中角色网格，在 Blender 文本编辑器里运行一次。

按当前帧、当前输出画幅创建五台等比例正交相机。角色应头顶朝 +Z，
正面朝 -Y。只计算选中的网格，曲线发束和未实体化的实例请另留余量。
相机在“对照机位”集合里。用场景属性中的相机选择器切换机位。
脚本不改活动相机、不保存、不渲染。再次运行会保留旧机位并新建一组。
"""

import bpy
from mathutils import Vector


def make_cameras(context, margin=1.12):
    meshes = [obj for obj in context.selected_objects if obj.type == "MESH"]
    if context.mode != "OBJECT" or not meshes:
        raise ValueError("请在物体模式下选择要入镜的网格")
    graph = context.evaluated_depsgraph_get()
    corners = []
    for obj in meshes:
        view = obj.evaluated_get(graph)
        if view.data.vertices:
            corners.extend(view.matrix_world @ Vector(p) for p in view.bound_box)
    if not corners:
        raise ValueError("选中的网格没有顶点")
    low = Vector([min(p[i] for p in corners) for i in range(3)])
    high = Vector([max(p[i] for p in corners) for i in range(3)])
    center = (low + high) * 0.5
    size = (high - low).length
    if size < 1e-5:
        raise ValueError("网格尺寸过小，先检查单位和缩放")

    scene = context.scene
    render = scene.render
    aspect = ((render.resolution_x * render.pixel_aspect_x) /
              (render.resolution_y * render.pixel_aspect_y))
    views = {
        "正面": (0, -1, 0), "侧面": (1, 0, 0), "背面": (0, 1, 0),
        "斜角 +X": (1, -1, 0), "斜角 -X": (-1, -1, 0),
    }
    # Blender 的正交相机在 AUTO 模式下按画幅长边决定 ortho_scale。
    # 五台相机共用能容下最宽投影的画幅，版本间比较时直接沿用同一组。
    rotations = {}
    scale = max(abs(p.z - center.z) for p in corners) * max(1.0, aspect)
    for name, offset in views.items():
        rotation = (-Vector(offset)).to_track_quat("-Z", "Y")
        rotations[name] = rotation
        right = rotation @ Vector((1, 0, 0))
        width = max(abs((p - center).dot(right)) for p in corners)
        scale = max(scale, width * max(1.0, 1 / aspect))

    group = bpy.data.collections.new("对照机位")
    scene.collection.children.link(group)
    for name, offset in views.items():
        data = bpy.data.cameras.new(name)
        data.type = "ORTHO"
        data.ortho_scale = 2 * scale * margin
        data.clip_start = max(1e-6, size / 100)
        data.clip_end = 5 * size
        cam = bpy.data.objects.new("对照 · " + name, data)
        cam.location = center + Vector(offset).normalized() * (2 * size)
        cam.rotation_euler = rotations[name].to_euler()
        group.objects.link(cam)
    return group


if __name__ == "__main__":
    group = make_cameras(bpy.context)
    print(f"已创建 {group.name}，共 {len(group.objects)} 台正交相机")
