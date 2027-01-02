"""图片上传：格式白名单、体积与像素上限、内容合法性"""
import os

import allure
import yaml

from common.assert_handler import AssertHandler
from common.image_lib import make_base64_of_length, make_image

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

with open(os.path.join(DATA_DIR, "collage_data.yaml"), "r", encoding="utf-8") as _f:
    DATA = yaml.safe_load(_f)


@allure.feature("拼图工作台")
class TestImageUpload:

    @allure.story("上传 PNG 图片")
    def test_upload_png(self, api):
        body = api.upload("upload_png", make_image(400, 300), "png").json()

        a = AssertHandler()
        a.eq(body["code"], 200, "业务码")
        a.eq(body["data"]["width"], 400, "返回宽度")
        a.eq(body["data"]["height"], 300, "返回高度")
        a.eq(body["data"]["format"], "PNG", "返回格式")
        a.not_none(body["data"]["image_id"], "图片ID")
        a.finish()

    @allure.story("上传 JPG 图片")
    def test_upload_jpg(self, api):
        body = api.upload("upload_jpg", make_image(320, 240, fmt="JPEG"), "jpg").json()

        a = AssertHandler()
        a.eq(body["code"], 200, "业务码")
        a.eq(body["data"]["format"], "JPEG", "JPG 上传后格式为 JPEG")
        a.eq(body["data"]["width"], 320, "返回宽度")
        a.finish()

    @allure.story("不支持的格式被拒")
    def test_upload_unsupported_format(self, api):
        body = api.upload("upload.gif", make_image(), "gif").json()

        a = AssertHandler()
        a.eq(body["code"], 400, "格式不在白名单")
        a.contains(body["msg"], "不支持", "错误提示")
        a.finish()

    @allure.story("内容为空被拒")
    def test_upload_empty_content(self, api):
        body = api.upload("empty.png", "").json()

        a = AssertHandler()
        a.eq(body["code"], 400, "业务码")
        a.contains(body["msg"], "不能为空", "错误提示")
        a.finish()

    @allure.story("非法 base64 被拒")
    def test_upload_invalid_base64(self, api):
        body = api.upload("bad.png", "not-base64!!").json()

        a = AssertHandler()
        a.eq(body["code"], 400, "业务码")
        a.contains(body["msg"], "base64", "错误提示")
        a.finish()

    @allure.story("单边像素超限被拒")
    def test_upload_oversize_pixel(self, api):
        body = api.upload("big.png", make_image(4200, 200), "png").json()

        a = AssertHandler()
        a.eq(body["code"], 400, "业务码")
        a.contains(body["msg"], "4096", "错误提示")
        a.finish()

    @allure.story("上传准入：webp 格式与 4MB 体积边界")
    def test_upload_webp_and_bytes_boundary(self, api):
        """webp 在格式白名单内能解出图片；内容长度正好 4MB 放行，再多 4 个字符即被拦"""
        webp_cfg = DATA["upload_webp"]
        max_bytes = DATA["upload_limits"]["max_bytes"]

        webp = api.upload(
            "upload_webp",
            make_image(webp_cfg["width"], webp_cfg["height"], fmt="WEBP"),
            "webp",
        ).json()
        exact_content = make_base64_of_length(max_bytes)
        over_content = make_base64_of_length(max_bytes + 4)
        exact = api.upload("exact_4mb.png", exact_content, "png").json()
        over = api.upload("over_4mb.png", over_content, "png").json()

        a = AssertHandler()
        a.eq(webp["code"], 200, "webp 业务码")
        a.eq(webp["data"]["format"], webp_cfg["expect_format"], "webp 返回格式")
        a.eq(webp["data"]["width"], webp_cfg["width"], "webp 返回宽度")
        a.eq(webp["data"]["height"], webp_cfg["height"], "webp 返回高度")
        a.eq(len(exact_content), max_bytes, "合法端内容长度")
        a.eq(exact["code"], 200, "正好 4MB 应放行")
        a.eq(exact["data"]["width"], 40, "放行时仍能解析出图片宽度")
        a.eq(len(over_content), max_bytes + 4, "越界端内容长度")
        a.eq(over["code"], 400, "超过 4MB 应被拦")
        a.contains(over["msg"], "4MB", "错误提示")
        a.finish()
