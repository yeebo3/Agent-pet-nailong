# 奶龙贝利亚 Codex 宠物

这是一个 Codex 自定义桌面宠物包。宠物素材严格来自本仓库的本地透明 PNG 帧，没有重新生成角色图片。

## 目录

```text
assets/nailong_beliya/          原始素材包副本
scripts/build_codex_pet_from_assets.py
pets/nailong-beliya/            可直接安装的 Codex 宠物包
qa/                             contact sheet、预览 GIF 和校验结果
```

最终可安装文件：

```text
pets/nailong-beliya/pet.json
pets/nailong-beliya/spritesheet.webp
```

## 安装到 Codex

把宠物包复制到 Codex 自定义宠物目录：

```bash
mkdir -p ~/.codex/pets/nailong-beliya
cp pets/nailong-beliya/pet.json pets/nailong-beliya/spritesheet.webp ~/.codex/pets/nailong-beliya/
```

然后在 `~/.codex/config.toml` 的 `[desktop]` 段设置：

```toml
[desktop]
selected-avatar-id = "custom:nailong-beliya"
```

重启 Codex 或打开新窗口后生效。

## 重建 spritesheet

脚本依赖 Python 和 Pillow：

```bash
python3 -m pip install pillow
python3 scripts/build_codex_pet_from_assets.py
```

如果在 Codex 桌面运行时里，可以使用内置 Python：

```bash
/Users/yibo/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 scripts/build_codex_pet_from_assets.py
```

脚本会从 `assets/nailong_beliya/manifest.json` 读取动画帧，生成 Codex 固定规格的 atlas：

```text
1536x1872
8 columns x 9 rows
192x208 per cell
transparent WebP
```

## 状态映射

- `idle`: 奶龙常驻形态
- `running-right`: 奶龙右向移动
- `running-left`: 奶龙左向移动
- `waving`: 奶龙轻微动作
- `jumping`: 奶龙跳跃位移
- `failed`: 变身过程中的能量状态
- `waiting`: 奶龙等待
- `running`: 奶龙到贝利亚的变身过程
- `review`: 奶龙专注状态

为了避免透明背景下腹部出现空洞，脚本会在缩放前后填补角色内部封闭透明像素，只处理角色轮廓内部的透明洞，不给外部背景加底色。

## QA

QA 产物：

```text
qa/contact-sheet.png
qa/previews/*.gif
qa/validation.json
qa/run-summary.json
```

当前 `validation.json` 已通过 Codex pet atlas 校验：尺寸正确、透明通道正常、未使用格透明、无透明像素 RGB 残留。
