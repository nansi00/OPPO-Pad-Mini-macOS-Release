# 256 GB OPPO Pad mini 双系统部署记录与新环境交接指南

本仓库为 [`GuangYiDing/OPPO-Pad-Mini-macOS-Release`](https://github.com/GuangYiDing/OPPO-Pad-Mini-macOS-Release) 的个人 Fork，用于长期维护 **256 GB 版 OPPO Pad mini（`OPD2515` / `OP6548L1`，骁龙 8 Gen 5 `SM8845P`，12 GiB RAM）** 的 **Android（ColorOS）+ 原生 macOS 27.3（`26C5035r`）脱线双系统**。

> **安全提醒**：本文档不含任何本机私钥、芯片 ID、Wi-Fi 密码或个人隐私；所有本机备份与固件文件均保存在本地私有介质中（见文末“新环境迁移清单”）。

---

## 一、当前平板已落盘状态（2026-12-18）

### 1. LUN0（`/dev/block/sda`，4096 B 扇区，总计 `61,853,696` 扇区）最终分区表
| 分区 | 名称 | 4K LBA 范围 | 容量 | GPT 类型 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `p1..p14` | 原厂系统分区 | 原样不动 | — | 原样不动 | 0 字节改动 |
| `p15` | `userdata` | `4,379,372 .. 30,593,535` | **`100.0 GiB`** | `A03A` | 原厂 ColorOS / Android，完好无损 |
| `p16` | `unixnu` | `30,593,536 .. 61,591,295` | **`118.2 GiB`** | `8300` | 前端 `16.395 GiB` macOS `26C5035r` `SHNGROOT v2`（`manifest_sha256=d93a00b5...`）+ 中后段 **`96 GiB` 持久化 `SHNGDATA`** APFS Data 卷 |
| `p17` | `unixnu_esp` | `61,591,296 .. 61,853,439` | **`1.00 GiB`** | **`0700`**（Microsoft Basic Data，**严禁改为 `EF00`**） | 4096 B 扇区 FAT32 `UNIXNUESP`，含 **`v0.2.1` 双槽位**（`macos-stable` + `macos-next`）与 **`96 GiB` `scratch-data.img`** |

### 2. 脱线双系统引导配置
- `/mnt/vendor/persist/efisp/UniXNU.efi`（RAMDisk 优先版，`sha256=765ef1b5...`）
- `/mnt/vendor/persist/efisp/BOOTENTRIES`：保留原厂 `Normal Boot:ABL_normal.efi`，追加 `macOS 27.3:UniXNU.efi`
- **日常脱线切换**：
  - 平时开机默认进上次选择的系统；
  - 关机/重启亮屏前 **按住「音量上键 `Vol+`」约 1 秒** 弹出 SuperFb Boot Menu，选择 `macOS 27.3` 或 `Normal Boot`（Android）；
  - 在 macOS 桌面装好 `OPDTouchControl.app` 后，也可直接在菜单栏一键点「重启 / 切系统」或「GBL Fastboot」。
- **当前已初始化**：已用 `v0.2.1` + `96 GiB` 种子跑过一次 `data-reset=1`，`96 GiB` APFS Data 卷已落盘。**今后日常启动与升级严禁再加 `--init-data` / `data-reset=1`！**

---

## 二、在新工作环境首次接手后要做的最后 1 步（约 2 分钟）

新初始化的 `96 GiB` macOS `v0.2.1` 桌面首次连上 **带 WPA2/WPA3 密码的 Wi-Fi**（注意：当前 WCN7750 驱动对无密码 Open Wi-Fi 容易握手失败，请使用带密码的 WPA2/WPA3 路由器或手机热点），打开「系统设置 → 通用 → 共享 → 远程登录（Remote Login）」（默认账号/密码均为 `macos`），然后在新电脑上通过 SSH 一键部署本机固件与全套伴侣软件：

```bash
TABLET_IP=<平板局域网IP>

# 1. 拷贝从本机原厂 Android 提取的外置固件（激活 Iris 4 视频硬解 + ADSP 四向自动旋屏）
ssh macos@${TABLET_IP} "mkdir -p /Users/macos/Library/Firmware /Users/macos/OPDUnlock /Users/macos/OPDPenBridge"
scp vendor-fw-opd2515/vpu40_1v.mbn vendor-fw-opd2515/sensors_registry.bin \
    macos@${TABLET_IP}:/Users/macos/Library/Firmware/

# 2. 解压并安装 OPDTouchControl.app v3.0（液态玻璃控制中心 + 类 iPadOS 软键盘）
mkdir -p /tmp/opd-v3 /tmp/opd-hw /tmp/opd-unlock /tmp/opd-pen
zstd -d releases/companion/OPDTouchControl.app.tar.zst -c | tar -xf - -C /tmp/opd-v3
zstd -d releases/companion/opd-hw-check.tar.zst        -c | tar -xf - -C /tmp/opd-hw
zstd -d releases/companion/OPDUnlock-kit.tar.zst       -c | tar -xf - -C /tmp/opd-unlock
zstd -d releases/companion/OPDPenBridge-kit.tar.zst    -c | tar -xf - -C /tmp/opd-pen

scp -r /tmp/opd-v3/OPDTouchControl.app macos@${TABLET_IP}:/Applications/
scp /tmp/opd-hw/opd-hw-check           macos@${TABLET_IP}:/tmp/opd-hw-check
scp -r /tmp/opd-unlock/*               macos@${TABLET_IP}:/Users/macos/OPDUnlock/
scp -r /tmp/opd-pen/*                  macos@${TABLET_IP}:/Users/macos/OPDPenBridge/

# 3. 安装 CLI 工具、设置北京时间、配置开机自启并启动 OPDTouchControl v3.0
ssh macos@${TABLET_IP} 'bash -s' <<'EOF'
set -e
echo macos | sudo -S systemsetup -settimezone Asia/Shanghai || true
echo macos | sudo -S sntp -sS ntp.aliyun.com 2>/dev/null || true
echo macos | sudo -S mkdir -p /usr/local/bin
echo macos | sudo -S mv /tmp/opd-hw-check /usr/local/bin/opd-hw-check
echo macos | sudo -S chmod 755 /usr/local/bin/opd-hw-check
xattr -dr com.apple.quarantine /Applications/OPDTouchControl.app /Users/macos/OPDPenBridge/OPDPenBridge.app 2>/dev/null || true
cp -R /Users/macos/OPDPenBridge/OPDPenBridge.app /Applications/ 2>/dev/null || true
mkdir -p ~/Library/LaunchAgents
cp -f /Users/macos/OPDPenBridge/org.unixnu.opd-pen-bridge.plist ~/Library/LaunchAgents/ 2>/dev/null || true
open /Applications/OPDTouchControl.app
/usr/local/bin/opd-hw-check --doctor || true
EOF
```

安装完成后：
1. 在平板「系统设置 → 隐私与安全性 → 辅助功能」勾选 `OPDTouchControl`（点输入框自动弹软键盘），并在「通用 → 登录项」添加 `OPDTouchControl`。
2. 正常重启一次 macOS（**拔线脱线重启**）以激活 `vpu40_1v.mbn` 视频硬解与 `sensors_registry.bin` 自动旋屏。
3. 直接测试 `opd-hw-check --doctor`（验证 `smmu_err=0` 与 13 项硬件子系统）、**WorkBuddy / VS Code / Chrome**（`v0.2.1` 已合入 16 KiB VA 对齐补丁！）与 **OPPO Pencil 3**。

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
