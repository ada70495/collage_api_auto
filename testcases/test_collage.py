"""拼图合成与导出：模板、贴纸、多图拼接、格式转换"""
import os

import allure
import pytest
import yaml

from common.assert_handler import AssertHandler
from common.image_lib import image_size, make_band_image, make_image, pixel_at

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

with open(os.path.join(DATA_DIR, "collage_data.yaml"), "r", encoding="utf-8") as _f:
    DATA = yaml.safe_load(_f)

DEMO_1 = "img_demo_1"          # 400x300
DEMO_2 = "img_demo_2"          # 400x300
DEMO_3 = "img_demo_3"          # 300x400
DEMO_SHAPE = "img_demo_shape"  # 400x300
DEMO_ALPHA = "img_demo_alpha"  # 200x200 透明底


@allure.feature("拼图工作台")
class TestAsset:

    @allure.story("模板列表")
    def test_templates(self, api):
        body = api.templates().json()

        a = AssertHandler()
        a.eq(body["code"], 200, "业务码")
        a.eq(body["data"]["total"], 3, "模板数量")
        slots = {t["template_id"]: t["slots"] for t in body["data"]["list"]}
        a.eq(slots.get("row_2"), 2, "横向两格槽位数")
        a.eq(slots.get("row_3"), 3, "横向三格槽位数")
        a.eq(slots.get("grid_2x2"), 4, "四宫格槽位数")
        a.finish()

    @allure.story("贴纸列表")
    def test_stickers(self, api):
        body = api.stickers().json()

        a = AssertHandler()
        a.eq(body["code"], 200, "业务码")
        a.eq(body["data"]["total"], 4, "贴纸数量")
        a.gt(len(body["data"]["list"]), 0, "贴纸列表非空")
        a.finish()


@allure.feature("拼图工作台")
class TestCompose:

    @allure.story("横向两格拼接")
    def test_compose_row_2(self, api):
        body = api.compose("row_2", [DEMO_1, DEMO_2], gap=0).json()

        a = AssertHandler()
        a.eq(body["code"], 200, "业务码")
        a.eq(body["data"]["width"], 800, "两图等宽，总宽为两图之和")
        a.eq(body["data"]["height"], 300, "输出高度取较高的图")
        a.eq(image_size(body["data"]["base64"]), (800, 300), "产物实际尺寸")
        a.finish()

    @allure.story("横向两格带间距")
    def test_compose_row_2_with_gap(self, api):
        body = api.compose("row_2", [DEMO_1, DEMO_2], gap=10).json()

        a = AssertHandler()
        a.eq(body["data"]["width"], 810, "总宽需计入一格间距")
        a.eq(body["data"]["height"], 300, "间距不影响高度")
        a.finish()

    @allure.story("横向三格拼接")
    def test_compose_row_3(self, api):
        third = api.upload("row3-extra", make_image(400, 300), "png").json()["data"]["image_id"]
        body = api.compose("row_3", [DEMO_1, DEMO_2, third], gap=0).json()

        a = AssertHandler()
        a.eq(body["code"], 200, "业务码")
        a.eq(body["data"]["width"], 1200, "三图等宽，总宽为三图之和")
        a.eq(body["data"]["height"], 300, "输出高度")
        a.finish()

    @allure.story("四宫格拼接")
    def test_compose_grid(self, api):
        body = api.compose("grid_2x2", [DEMO_1, DEMO_2, DEMO_3, DEMO_SHAPE], gap=0).json()

        a = AssertHandler()
        a.eq(body["code"], 200, "业务码")
        a.eq(body["data"]["cell"], 400, "方格边长取所有图最大边")
        a.eq(body["data"]["width"], 800, "四宫格宽度 = 2*cell")
        a.eq(body["data"]["height"], 800, "四宫格高度 = 2*cell")
        a.finish()

    @allure.story("图片数量与模板不匹配被拒")
    def test_compose_count_mismatch(self, api):
        body = api.compose("row_2", [DEMO_1, DEMO_2, DEMO_3]).json()

        a = AssertHandler()
        a.eq(body["code"], 400, "业务码")
        a.contains(body["msg"], "需要 2 张", "错误提示")
        a.finish()

    @allure.story("模板不存在返回 404")
    def test_compose_template_not_found(self, api):
        body = api.compose("grid_3x3", [DEMO_1, DEMO_2]).json()

        a = AssertHandler()
        a.eq(body["code"], 404, "业务码")
        a.contains(body["msg"], "模板不存在", "错误提示")
        a.finish()

    @allure.story("模板校验先于槽位校验")
    def test_compose_template_checked_before_slots(self, api):
        """模板不存在时直接返回 404，错误提示不涉及槽位数量"""
        cfg = DATA["missing_template"]
        ids = [DEMO_1, DEMO_2, DEMO_3, DEMO_SHAPE][: cfg["slots"]]
        body = api.compose(cfg["template_id"], ids).json()

        a = AssertHandler()
        a.eq(body["code"], 404, "业务码")
        a.contains(body["msg"], "模板不存在", "错误提示")
        a.eq("需要" in body["msg"], False, "提示里不应出现槽位数量")
        a.finish()

    @allure.story("四宫格混排竖图的裁剪位置")
    def test_compose_grid_mixed_ratio_crop(self, api):
        """竖图 300x400 按 cover 缩到 400 方格后上下各省 67 行，产物里仍是原图的上红下蓝"""
        cfg = DATA["grid_mixed_ratio"]
        band = cfg["band"]
        band_id = api.upload(
            "mixed-ratio",
            make_band_image(
                band["width"], band["height"], tuple(band["top"]), tuple(band["bottom"])
            ),
            "png",
        ).json()["data"]["image_id"]

        body = api.compose(
            cfg["template_id"], [DEMO_1, band_id, DEMO_2, DEMO_1], gap=cfg["gap"]
        ).json()

        a = AssertHandler()
        a.eq(body["code"], 200, "业务码")
        a.eq(body["data"]["cell"], 400, "方格边长取所有图的最大边")
        a.eq((body["data"]["width"], body["data"]["height"]), (800, 800), "四宫格整体尺寸")

        out = body["data"]["base64"]
        a.eq(tuple(band["top"]), tuple(pixel_at(out, 600, 50)[:3]), "竖图上半段落在格子顶部")
        a.eq(tuple(band["bottom"]), tuple(pixel_at(out, 600, 350)[:3]), "竖图下半段落在格子底部")
        a.eq(tuple(band["top"]), tuple(pixel_at(out, 600, 195)[:3]), "分界线上方仍是上半段颜色")
        a.eq(tuple(band["bottom"]), tuple(pixel_at(out, 600, 205)[:3]), "分界线下方的下半段颜色")
        a.eq(pixel_at(out, 420, 100), pixel_at(out, 780, 100), "同一行左右同色，横向无偏移")
        a.finish()

    @allure.story("拼图间距边界")
    @pytest.mark.parametrize("case", DATA["gap_cases"], ids=lambda c: c["case_name"])
    def test_compose_gap_boundary(self, api, case):
        body = api.compose("row_2", [DEMO_1, DEMO_2], gap=case["gap"]).json()

        a = AssertHandler()
        a.eq(body["code"], case["expect"], "业务码")
        if case["expect"] == 200:
            a.eq(body["data"]["width"], 800 + case["gap"], "总宽 = 两图之和 + 间距")
        elif case.get("msg"):
            a.contains(body["msg"], case["msg"], "错误提示")
        a.finish()


@allure.feature("拼图工作台")
class TestExport:

    @allure.story("导出 PNG 保留透明通道")
    def test_export_png(self, api):
        body = api.export(DEMO_ALPHA, "png").json()

        a = AssertHandler()
        a.eq(body["code"], 200, "业务码")
        a.eq(body["data"]["format"], "PNG", "导出格式")
        a.eq(body["data"]["mode"], "RGBA", "PNG 保留 alpha 通道")
        a.eq(body["data"]["width"], 200, "导出宽度")
        a.finish()

    @allure.story("透明图导出 JPG 合成白底")
    def test_export_jpg_from_alpha(self, api):
        body = api.export(DEMO_ALPHA, "jpg", quality=90).json()

        a = AssertHandler()
        a.eq(body["code"], 200, "业务码")
        a.eq(body["data"]["format"], "JPEG", "导出格式")
        a.eq(body["data"]["mode"], "RGB", "JPEG 不支持 alpha，应转为 RGB")
        a.finish()

    @allure.story("PNG 与 JPG 导出尺寸一致")
    def test_export_png_jpg_same_size(self, api):
        """同一张不透明图分别导 PNG 与 JPG，响应尺寸与解码后的实际尺寸都保持一致"""
        cfg = DATA["export_size_parity"]
        results = {fmt: api.export(cfg["image_id"], fmt).json() for fmt in cfg["formats"]}

        a = AssertHandler()
        for fmt, body in results.items():
            a.eq(body["code"], 200, f"{fmt} 导出业务码")
        png, jpg = results["png"]["data"], results["jpg"]["data"]
        a.eq((png["width"], png["height"]), tuple(cfg["expected"]), "PNG 响应尺寸")
        a.eq((jpg["width"], jpg["height"]), tuple(cfg["expected"]), "JPG 响应尺寸")
        a.eq(image_size(png["base64"]), image_size(jpg["base64"]), "两种格式解码后的实际尺寸一致")
        a.eq(png["format"], "PNG", "PNG 导出格式")
        a.eq(jpg["format"], "JPEG", "JPG 导出格式")
        a.finish()

    @allure.story("导出质量两端：1 与 100 的产物体积")
    def test_export_quality_edges(self, api):
        """同一张图按质量 1 与 100 导出 JPEG，尺寸一致、低质量的产物体积更小"""
        low = api.export(DEMO_2, "jpg", quality=DATA["export_quality"]["lowest"]).json()
        high = api.export(DEMO_2, "jpg", quality=DATA["export_quality"]["highest"]).json()

        a = AssertHandler()
        a.eq(low["code"], 200, "质量 1 业务码")
        a.eq(high["code"], 200, "质量 100 业务码")
        a.eq(low["data"]["format"], "JPEG", "低质量导出格式")
        a.eq(high["data"]["format"], "JPEG", "高质量导出格式")
        a.eq((low["data"]["width"], low["data"]["height"]), (400, 300), "低质量导出尺寸不变")
        a.eq((high["data"]["width"], high["data"]["height"]), (400, 300), "高质量导出尺寸不变")
        a.eq(
            len(low["data"]["base64"]) < len(high["data"]["base64"]),
            True,
            "质量 1 的产物体积小于质量 100",
        )
        a.finish()

    @allure.story("非法导出格式被拒")
    def test_export_invalid_format(self, api):
        body = api.export(DEMO_ALPHA, "webp").json()

        a = AssertHandler()
        a.eq(body["code"], 400, "业务码")
        a.contains(body["msg"], "png/jpg", "错误提示")
        a.finish()

    @allure.story("导出质量越界被拒")
    def test_export_quality_boundary(self, api):
        body = api.export(DEMO_1, "jpg", quality=0).json()

        a = AssertHandler()
        a.eq(body["code"], 400, "业务码")
        a.contains(body["msg"], "1-100", "错误提示")
        a.finish()
