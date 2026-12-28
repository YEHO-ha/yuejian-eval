# SHA256 完整性报告（SHA256_INTEGRITY_REPORT）

- 版本：`yuejian-eval 0.6.0rc1`
- 产品源码提交：`eeb9f9b644c6f803a7a7a7e54852f14cafbe60be`
- 交付目录：`rc7_release_final_r21`（R2.1 独立目录，不覆盖 R2）
- 校验算法：SHA-256；逐文件计算，统一清单 `RELEASE_SHA256.txt`（按相对路径排序）。
- 清单文件数：**44 个**（不含 `RELEASE_SHA256.txt` 自身；交付目录实际 45 个文件）
- 校验结果：**0 个缺失、0 个哈希不匹配**。

## 覆盖范围

- wheel 1 个
- 源码 zip 1 个
- 审计/交付文档 20 个
- 真实截图 21 个
- `.gitattributes` 1 个（固定 LF，确保跨平台 SHA 可复核）

## 复核方式

在交付目录执行 `sha256sum -c RELEASE_SHA256.txt`，应全部显示 `OK`。
如需复核 wheel 内容（而非仅文件层），可解包后比较 173 个成员的逐成员 SHA；三次构建成员 SHA 差异为 `[]`。

## 说明

- ZIP 内部时间戳会导致不同次构建的 wheel **文件 SHA** 不同；本清单绑定的是本次交付的实际文件，不宣称跨构建 bit-for-bit。
- 清单在脱敏后的 ZIP 与全部文档定稿之后生成；`RELEASE_SHA256.txt` 自身不列入自身清单。
