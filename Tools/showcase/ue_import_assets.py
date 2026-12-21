"""Import the Showcase art (TestTrust/ArtSource, fetched by Tools/fetch_assets.py) into /Game/Showcase/Art.

Runs inside the editor (UE 5.8.4 Python), through the queue:
    Tools/showcase/ue_python.bat Tools/showcase/ue_import_assets.py

- glTF models go through Interchange with a copy of Epic's default glTF pipeline stack (BaseEngine.ini, ContentImportSettings),
  changed in four ways: the parts of a model are combined into one static mesh (a prop is one mesh), Nanite is on, no
  collision is generated (nothing in the Showcase collides), and every mesh is imported as a static mesh (the vice, the
  tool chest, the power box and the desk lamp are rigged; the Showcase needs them as props).
- Poly Haven texture sets (their glTF is only a preview sphere) import as plain textures: colour, normal, roughness and
  the packed AO/roughness/metal map.
- The HDRI imports as a long-lat cube map (the texture pipeline's default), used by the sky and the fog.
Writes Saved/showcase_import_report.json: every static mesh with its bounds and material slots (the scene script uses it).
Copied from UE5-SpawnPacer's Showcase pipeline and adapted (no separate-parts models, no generated textures).
"""
import glob
import json
import os

import unreal

PROJECT = os.path.normpath(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
ART = os.path.join(PROJECT, "ArtSource")
DEST = "/Game/Showcase/Art"
PIPE_COMBINED = "/Game/Showcase/Import/PL_ShowcaseGLTFCombined"
GLTF_PIPE = "/Interchange/Pipelines/DefaultGLTFPipeline.DefaultGLTFPipeline"
TEXTURE_SETS = {"concrete_floor_worn_001", "concrete_wall_004", "brown_planks_05", "corrugated_iron_02", "fine_grained_wood",
                "brown_mud_dry"}

assets = unreal.EditorAssetLibrary
manager = unreal.InterchangeManager.get_interchange_manager_scripted()


def log(msg):
    unreal.log("SHOWCASE_IMPORT " + msg)


def pipeline_copy(path: str) -> str:
    if not assets.does_asset_exist(path):
        source = unreal.load_asset("/Interchange/Pipelines/DefaultGLTFAssetsPipeline.DefaultGLTFAssetsPipeline")
        assets.duplicate_loaded_asset(source, path)
    pipe = unreal.load_asset(path)
    mesh = pipe.get_editor_property("mesh_pipeline")
    mesh.set_editor_property("combine_static_meshes_behavior", unreal.InterchangeCombineStaticMeshesBehavior.ALL)
    mesh.set_editor_property("build_nanite", True)
    mesh.set_editor_property("collision", False)   # bCollision: no collision shapes
    common = pipe.get_editor_property("common_meshes_properties")
    common.set_editor_property("force_all_mesh_as_type", unreal.InterchangeForceMeshType.IFMT_STATIC_MESH)
    common.set_editor_property("bake_meshes", True)
    assets.save_asset(path, only_if_is_dirty=False)
    return pipe.get_path_name()


def import_file(path: str, content_path: str, pipelines=None) -> None:
    params = unreal.ImportAssetParameters()
    params.is_automated = True
    params.replace_existing = True
    if pipelines:
        params.override_pipelines = [unreal.SoftObjectPath(p) for p in pipelines]
    source = manager.create_source_data(path)
    ok = manager.import_asset(content_path, source, params)
    log(f"{'ok  ' if ok else 'FAIL'} {os.path.basename(path)} -> {content_path}")


def set_texture(path: str, normal: bool, srgb: bool) -> None:
    tex = unreal.load_asset(path)
    if not tex:
        return
    if normal:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    tex.set_editor_property("srgb", srgb)
    assets.save_asset(path, only_if_is_dirty=False)


def main():
    # A commandlet doesn't scan the asset registry up front; scan the folders this script reads or lists.
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game", "/Interchange"], True)
    combined = pipeline_copy(PIPE_COMBINED)
    for gltf in sorted(glob.glob(os.path.join(ART, "polyhaven", "*", "*.gltf"))):
        asset_id = os.path.basename(os.path.dirname(gltf))
        if asset_id in TEXTURE_SETS:
            for tex in sorted(glob.glob(os.path.join(os.path.dirname(gltf), "textures", "*.jpg"))):
                import_file(tex, f"{DEST}/{asset_id}")
        else:
            import_file(gltf, f"{DEST}/{asset_id}", [combined, GLTF_PIPE])
    for hdr in sorted(glob.glob(os.path.join(ART, "polyhaven", "*", "*.hdr"))):
        import_file(hdr, f"{DEST}/{os.path.basename(os.path.dirname(hdr))}")
    manager.wait_until_all_tasks_done(False)

    # Texture settings Interchange can't know from a file name: normal maps and linear data maps.
    for asset_id in TEXTURE_SETS:
        for path in assets.list_assets(f"{DEST}/{asset_id}", recursive=True, include_folder=False):
            name = path.rsplit("/", 1)[-1].split(".")[0]
            if "_nor_gl_" in name:
                set_texture(path, normal=True, srgb=False)
            elif "_rough_" in name or "_arm_" in name:
                set_texture(path, normal=False, srgb=False)

    report = {}
    for path in assets.list_assets(DEST, recursive=True, include_folder=False):
        obj = unreal.load_asset(path)
        if isinstance(obj, unreal.StaticMesh):
            box = obj.get_bounding_box()
            report[obj.get_path_name()] = {
                "min": [box.min.x, box.min.y, box.min.z], "max": [box.max.x, box.max.y, box.max.z],
                "slots": [str(m.material_slot_name) + "=" + (m.material_interface.get_path_name() if m.material_interface else "None")
                          for m in obj.get_editor_property("static_materials")],
                "nanite": obj.get_editor_property("nanite_settings").enabled}
        elif not isinstance(obj, (unreal.MaterialInterface,)):
            report[obj.get_path_name()] = {"class": obj.get_class().get_name()}
    out = os.path.join(PROJECT, "Saved", "showcase_import_report.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    assets.save_directory(DEST, only_if_is_dirty=True, recursive=True)
    log(f"report -> {out} ({len(report)} assets)")


main()
