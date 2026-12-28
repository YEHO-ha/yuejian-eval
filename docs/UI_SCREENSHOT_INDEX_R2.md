# UI 最终截图索引（R2.1/UI_SCREENSHOT_INDEX_R2）

- 版本：0.6.0rc1
- 产品源码提交：`eeb9f9b`（R2/R2.1）
- 截图来源：真实 `tools/studio_server.py` + 真实 Edge；R2 交互截图由 Playwright 驱动真实 Edge 完成。
- 目录：`docs/screenshots/`

## 一、R2 新增截图（真实交互）

| 截图 | 页面/状态 | 采集方式 |
|---|---|---|
| `final_1366_dark_home.png` | 首页深色 | 点击 `#themeBtn` 后截取 |
| `final_1366_dark_work.png` | 工作台深色 | 同一次真实浏览器会话 `show('work')` |
| `final_1366_dark_data.png` | 数据集深色 | 同一次会话 `show('data')` |
| `final_1366_dark_hist.png` | 历史深色 | 同一次会话 `show('hist')` |
| `final_1366_dark_infer.png` | 推理深色 | 同一次会话 `show('infer')` |
| `final_1366_dark_settings.png` | 设置深色 | 同一次会话 `show('settings')` |
| `final_empty_data_1366.png` | 空数据集状态 | 全新空数据目录，真实 `/api/store` 返回空 |
| `final_empty_hist_1366.png` | 空历史状态 | 同一空目录，历史页“（还没有运行记录）” |
| `final_error_work_1366.png` | 错误状态 | 工作台未选 samples 点击“预览与字段识别”，显示“请选择 samples 文件” |

## 二、既有截图（保留）

- `final_1366_light_home/work/data/hist/infer/settings.png`（6）
- `final_1920_light_home/work/data/hist/infer/settings.png`（6）
- 另有早期 1920/1366 深浅色截图，合计当前 21 张 `final_*.png`。

## 三、实际主题切换证据

- 初始 `?theme=light`：`body.className` 含 `light`。
- 点击 `#themeBtn`：`body.light` 被移除，页面进入深色主题。
- 深色截图像素主色约为 `#17222E` / `#0F1720`，不是浅色白底。
- 截图来自真实运行页面，不是设计稿。

## 四、其他验收

- 1366×768 与 1920×1080 全部页面 `scrollWidth == 内容宽度`，无横向溢出（见 `UI_UX_FINAL_REPORT.md` 第五节）。
- 空状态/错误状态均有明确文案，不静默空白。
- 主题切换、页面切换、搜索/分页均为真实 DOM 操作。

## 五、说明

- 截图目录中的 `final_*.png` 为最终索引；历史轮次截图保留不删除，满足“不得删除已有验收证据”。
- 如只看最终交付，请以本索引列出的 R2 9 张 + 既有 12 张和早期 15 张为准。
