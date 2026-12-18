# 256 GB OPPO Pad mini 双系统部署记录与新环境交接指南

本仓库为 [`GuangYiDing/OPPO-Pad-Mini-macOS-Release`](https://github.com/GuangYiDing/OPPO-Pad-Mini-macOS-Release) 的个人 Fork，用于长期维护 **256 GB 版 OPPO Pad mini（`OPD2515` / `OP6548L1`，骁龙 8 Gen 5 `SM8845P`，12 GiB RAM）** 的 **Android（ColorOS）+ 原生 macOS 27.3（`26C5035r`）脱线双系统**。

> **安全提醒**：本文档不含任何本机私钥、芯片 ID、Wi-Fi 密码或个人隐私；所有本机备份与固件文件均保存在本地私有介质中（见文末“新环境迁移清单”）。

---

## 一、当前平板已落盘状态（2026-12-18 · `v0.2.2` 终态）

### 1. LUN0（`/dev/block/sda`，4096 B 扇区，总计 `61,853,696` 扇区）最终分区表
| 分区 | 名称 | 4K LBA 范围 | 容量 | GPT 类型 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `p1..p14` | 原厂系统分区 | 原样不动 | — | 原样不动 | 0 字节改动 |
| `p15` | `userdata` | `4,379,372 .. 30,593,535` | **`100.0 GiB`** | `A03A` | 原厂 ColorOS / Android，完好无损 |
| `p16` | `unixnu` | `30,593,536 .. 61,591,295` | **`118.2 GiB`** | `8300` | 前端 `16.395 GiB` macOS `26C5035r` `SHNGROOT v2` + 中后段 **`96 GiB` 持久化 `SHNGDATA`** APFS Data 卷（已部署固件、`OPDTouchControl v0.2.2`、`OPDUnlock`、`OPDPenBridge`、`OPDInputMethod` 雾凇拼音、官方 `Command Line Tools for Xcode 27.3`） |
| `p17` | `unixnu_esp` | `61,591,296 .. 61,853,439` | **`1.00 GiB`** | **`0700`**（Microsoft Basic Data，**严禁改为 `EF00`**） | 4096 B 扇区 FAT32 `UNIXNUESP`，含 **`v0.2.2` 默认槽（`macos-stable`）+ `v0.2.1` 备份槽（`macos-next`）**、新版 **`DarwinBoot.efi`**（`b2a49511…`，纯 UFS 冷启 USB 修复）、`[ui] scale = 4`（4 项同屏显示）与 **`96 GiB` `scratch-data.img`** |

### 2. 脱线双系统与 0 按键 GBL 引导配置
- `/dev/block/sde88`（`efisp` 前 71 块）：已刷入带 `0001-sfb-oneshot-gbl-fastboot-0x3d.patch` 的 **`BDS-0x3d.efi`**（`290,816 B`，`sfb-oneshot: 0x3d-74ed59f`）；原始 3 MiB 备份留存于本地私有备份目录 `backup-opd2515-orig/efisp-backup-before-0x3d.img`。
- `/mnt/vendor/persist/efisp/UniXNU.efi`（RAMDisk 优先版，`sha256=765ef1b5...`）与 `BOOTENTRIES`（`Normal Boot:ABL_normal.efi` + `macOS 27.3:UniXNU.efi`）。
- **日常脱线切换**：
  - 平时开机默认进 `macOS 27.3 v0.2.2`（UniXNU `scale = 4` 同屏完整显示 4 项）；
  - 进 **GBL Fastboot**：直接在 macOS 菜单栏 `OPDTouchControl` 点 **「GBL Fastboot」**（0 按键 3 秒直达，一次性标记，下次正常重启自动恢复 macOS）；
  - 切回 **Android**：重启亮屏前按住 **「音量上键 `Vol+`」约 1 秒** 弹出 BDS 菜单，选择 `Normal Boot`。
- **已验证上游反馈**：
  - Issue #1（已合入 `v0.2.1`）：16 KiB VA/ASLR 对齐修复 Electron 35+ / WorkBuddy；
  - Issue #4：跨容器 ROSV 下 `xcode-select --install` / `installer -target /` 空间预检失败根因与 `scripts/install_clt_273.sh` 绕过方案；
  - Issue #5：UniXNU `scale = 4`、`0x3e` 0 按键切 Android（本 Fork 已附编译通过的 `board/opd2515/patches/efisp/0002-sfb-oneshot-android-0x3e.patch`）、0 切 Android GBL Fastboot 刷写 ESP 以及 `s2idle` / PD 9V / USB Host 路线图。

---

## 二、常用维护脚本（本 Fork 新增）

1. **0 切 Android 一键更新 `p17 unixnu_esp`（约 11 秒）**：
   - 在 macOS 点「GBL Fastboot」0 按键进入 Fastboot，然后在宿主机运行：
     ```bash
     python3 scripts/flash_esp_fastboot.py \
       --base-esp /path/to/p17-esp-v022-scale4.img \
       --boot-img releases/opd2515-macos-27.3-boot.img \
       --darwinboot releases/efi/DarwinBoot.efi \
       --slot stable --scale 4 \
       --out /tmp/p17-esp-new.img --flash --reboot
     ```
2. **在 macOS 27.3 平板重装官方 Command Line Tools（Python/Git/Clang/Swift/SDK）**：
   ```bash
   bash scripts/install_clt_273.sh
   ```

---

## 三、未来如何无损同步上游新版本（`v0.2.2+`）

```bash
# 1. 拉取上游 GuangYiDing 最新版本并合并到个人 fork
git fetch upstream
git merge upstream/main
git push origin main

# 2. 用 96 GiB 自定义种子生成新版纯内存测试镜像（严禁加 --init-data！）
bash scripts/boot_macos.sh --seed /path/to/scratch-data-96g.img

# 3. 确认新版无异常后，在原厂 Android Root ADB 下使用双槽位工具先更新 next 槽位，实测无误再升格 stable：
#    详见 docs/UPGRADE_GUIDE.md
```

---

## 四、重要红线与 1 分钟无损回滚

### 绝对红线
1. **`p17 unixnu_esp` 必须始终为 `0700`（Microsoft Basic Data），绝对不能改为 `EF00`**（否则会抢占 LUN4 原厂 `sde88`）。
2. **严禁**对 `boot_*`、`abl_*`、`xbl_*`、`sde88`、`persist`、`userdata`（`p15`）执行 `fastboot flash` / `erase` / `format`。
3. **日常启动与升级严禁使用 `--init-data` / `data-reset=1`**（会清空 96 GiB macOS Data 卷）。
4. **切勿开启 macOS 系统自带的「辅助功能键盘（Accessibility Keyboard）」**（会与 Goodix 直触冲突导致乱点 Dock；请始终使用 `OPDTouchControl.app` 自带的液态玻璃软键盘）。

### 1 分钟回滚回改盘前原厂状态（在原厂 Android Root ADB 下）
将私有备份目录 `backup-opd2515-orig/` 中的 `sda-gpt-primary.orig`、`sda-gpt-backup.orig`、`BOOTENTRIES.orig` 推入 `/data/local/tmp/` 后按 `docs/DUALBOOT_GUIDE.md` 第七节还原 GPT 主备扇区与 `BOOTENTRIES`，重启即 100% 恢复原厂状态。
