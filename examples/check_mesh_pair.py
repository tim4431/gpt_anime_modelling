"""在 Blender 物体模式选两个网格，在文本编辑器中运行。

默认只看当前帧。如需逐帧筛查，先在时间轴设好起止帧，再把 CHECK_TIMELINE
改为 True。物理模拟请先烘焙。脚本使用视口中求值后的网格，不保存工程。
结果包含接触面和接缝，需要回到画面判断。完全包在内部而没有表面相交的
物体、未实体化的实例和两帧之间的穿越都可能漏检。
"""

import bpy
from mathutils.bvhtree import BVHTree

CHECK_TIMELINE = False


def world_tree(obj, graph):
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.data
    mesh.calc_loop_triangles()
    if not mesh.loop_triangles:
        raise ValueError(f"{obj.name} 在当前帧没有可检测的三角面")
    matrix = evaluated.matrix_world
    points = [matrix @ vertex.co for vertex in mesh.vertices]
    triangles = [tri.vertices[:] for tri in mesh.loop_triangles]
    return BVHTree.FromPolygons(points, triangles, all_triangles=True)


def check_pair(context, timeline=False):
    objects = context.selected_objects
    if context.mode != "OBJECT" or len(objects) != 2 or any(o.type != "MESH" for o in objects):
        raise ValueError("请在物体模式下只选两个网格物体")
    scene = context.scene
    original = scene.frame_current, scene.frame_subframe
    frames = range(scene.frame_start, scene.frame_end + 1) if timeline else [original[0]]
    hits = []
    print(" ↔ ".join(o.name for o in objects))
    try:
        for frame in frames:
            if timeline:
                scene.frame_set(frame)
            graph = context.evaluated_depsgraph_get()
            a, b = (world_tree(obj, graph) for obj in objects)
            count = len(a.overlap(b))
            if count:
                hits.append((frame, count))
                print(f"第 {frame} 帧  {count} 对候选相交三角面")
    finally:
        if timeline:
            scene.frame_set(original[0], subframe=original[1])
    return hits


def main():
    hits = check_pair(bpy.context, CHECK_TIMELINE)
    summary = [f"有 {len(hits)} 帧需要复查" if hits else "所查帧未检出表面相交"]
    if hits:
        peak = max(hits, key=lambda item: item[1])
        summary.append(f"首次在第 {hits[0][0]} 帧，最多在第 {peak[0]} 帧（{peak[1]} 对）")
    print(*summary, sep="\n")
    if not bpy.app.background:
        def draw(menu, _context):
            for line in summary:
                menu.layout.label(text=line)

        bpy.context.window_manager.popup_menu(draw, title="网格相交初筛")


if __name__ == "__main__":
    main()
