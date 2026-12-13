// Rocket 管理器专用启动器。
//
// 用途：Rocket 的 START 指向本 exe，本 exe 转去跑 azurpro-start.bat（本地服 8 步链：
// 清残留 python → LurukaPS 32001 → udp_sink → probe 8443 → 端口检查 → 容器独占探针 →
// 起游戏 → 等 35 s 应用热层），自己立即退出。
//
// 为什么这样做：Rocket 的启动是「直接 CreateProcess 游戏 exe」，不带本地服前置，
// 也不做容器独占检查；而它认游戏只靠进程名（AzurPromiliaJP.exe），所以上游换成
// 本启动器不影响它后续对齐 mod 键表。
package main

import (
	"os/exec"
)

const (
	batDir = `D:\SteamLibrary\Game\YostarGames`
	bat    = `azurpro-start.bat`
)

func main() {
	// start "" <bat>：独立控制台窗口，父进程立即退出，命令继续跑
	c := exec.Command("cmd.exe", "/c", "start", "", bat)
	c.Dir = batDir
	_ = c.Start()
}
