// azur-inject.exe — 起游戏并内存注入 d3d11.dll（3DMigoto loader 语义），给 azurpro-start.bat 用。
//
// 为什么需要它：Rocket 的注入只发生在「它自己起的游戏」上（High 子进程 CreateProcess + 内存注入，
// 不落文件）。要在 bat 里复现同样效果，就得自己当那个 loader：
//   1) CreateProcess(游戏 exe, CREATE_SUSPENDED) —— 必须在主线程放行前注入，3DMigoto 才能 hook 到 d3d11
//   2) VirtualAllocEx + WriteProcessMemory 写入 DLL 全路径
//   3) CreateRemoteThread(LoadLibraryW) 让游戏进程自己加载 DLL
//   4) ResumeThread 放行主线程
//
// 🔴 必须与游戏同完整性级别（High）运行：游戏 exe 会自提权，注入器若为 Medium 则注入无效。
//    由 bat 以管理员启动（一次 UAC），游戏作为本进程子进程直接是 High，不再二次提权。
//
// 用法：
//   azur-inject.exe <游戏 exe 绝对路径> <dll 绝对路径> [游戏参数...]
// 判据：
//   回执 `OK|pid=<n>|dll=<path>` 且游戏窗口出现；游戏内 mod 生效（不进游戏目录落任何 DLL）。
package main

import (
	"fmt"
	"os"
	"path/filepath"
	"syscall"
	"time"
	"unsafe"
)

const (
	createSuspended = 0x00000004
	memCommit       = 0x00001000
	memReserve      = 0x00002000
	pageReadWrite   = 0x04
	infinite        = 0xFFFFFFFF
)

var (
	k32                    = syscall.NewLazyDLL("kernel32.dll")
	procCreateProcessW     = k32.NewProc("CreateProcessW")
	procVirtualAllocEx     = k32.NewProc("VirtualAllocEx")
	procWriteProcessMemory = k32.NewProc("WriteProcessMemory")
	procCreateRemoteThread = k32.NewProc("CreateRemoteThread")
	procWaitForSingleObject = k32.NewProc("WaitForSingleObject")
	procResumeThread       = k32.NewProc("ResumeThread")
	procCloseHandle        = k32.NewProc("CloseHandle")
	procGetProcAddress     = k32.NewProc("GetProcAddress")
	procGetModuleHandleW   = k32.NewProc("GetModuleHandleW")
	procGetExitCodeThread  = k32.NewProc("GetExitCodeThread")
	procTerminateProcess   = k32.NewProc("TerminateProcess")
)

type startupInfoW struct {
	Cb            uint32
	_             uint32
	LpReserved    *uint16
	LpDesktop     *uint16
	LpTitle       *uint16
	DwX           uint32
	DwY           uint32
	DwXSize       uint32
	DwYSize       uint32
	DwXCountChars uint32
	DwYCountChars uint32
	DwFillAttr    uint32
	DwFlags       uint32
	WShowWindow   uint16
	CbReserved2   uint16
	LpReserved2   *byte
	HStdInput     syscall.Handle
	HStdOutput    syscall.Handle
	HStdError     syscall.Handle
}

type processInformation struct {
	HProcess    syscall.Handle
	HThread     syscall.Handle
	DwProcessId uint32
	DwThreadId  uint32
}

var logFile *os.File

func say(format string, a ...interface{}) {
	s := fmt.Sprintf(format, a...)
	// 2026-12-17：先落回执文件、后打屏——console 若被 QuickEdit 选中态挂住
	// （候选之一，见 F/2026-12-17_stale-rocket-inject-hang-readcode），
	// 文件里仍能看到完整阶段序列。
	if logFile != nil {
		logFile.WriteString(s)
	}
	fmt.Print(s)
}

func fatal(stage string, err error) {
	msg := fmt.Sprintf("ERR|%s|%v\n", stage, err)
	if logFile != nil {
		logFile.WriteString(msg)
	}
	fmt.Print(msg)
	os.Exit(1)
}

func failProc(pi *processInformation, stage string, err error) {
	procTerminateProcess.Call(uintptr(pi.HProcess), 1)
	fatal(stage, err)
}

func mustPtr(s string) *uint16 {
	p, _ := syscall.UTF16PtrFromString(s)
	return p
}

func main() {
	if len(os.Args) < 3 {
		fmt.Println("usage: azur-inject.exe <game.exe> <dll> [game args...]")
		os.Exit(2)
	}
	exe := os.Args[1]
	dll := os.Args[2]
	// 回执落 injector\last_inject.txt（Start-Process -Verb RunAs 的 stdout 看不到；2026-12-15）
	if self, err := os.Executable(); err == nil {
		logFile, _ = os.Create(filepath.Join(filepath.Dir(self), "last_inject.txt"))
		if logFile != nil {
			defer logFile.Close()
		}
	}
	if _, err := os.Stat(exe); err != nil {
		fatal("exe_not_found", err)
	}
	if st, err := os.Stat(dll); err != nil {
		fatal("dll_not_found", err)
	} else if st.IsDir() {
		// 含空格路径被拆参数的典型后果：argv[2] 落在 "…\Rocket"（目录）上——必须当场出声
		fatal("dll_is_directory", fmt.Errorf("%s", dll))
	}

	cmdline := `"` + exe + `"`
	for _, a := range os.Args[3:] {
		cmdline += " " + a
	}
	exeW, _ := syscall.UTF16PtrFromString(exe)
	cmdW, _ := syscall.UTF16PtrFromString(cmdline)
	cwdW, _ := syscall.UTF16PtrFromString(filepath.Dir(exe))

	var si startupInfoW
	si.Cb = uint32(unsafe.Sizeof(si))
	var pi processInformation

	r, _, e := procCreateProcessW.Call(
		uintptr(unsafe.Pointer(exeW)), uintptr(unsafe.Pointer(cmdW)),
		0, 0, 0, createSuspended, 0,
		uintptr(unsafe.Pointer(cwdW)),
		uintptr(unsafe.Pointer(&si)), uintptr(unsafe.Pointer(&pi)))
	if r == 0 {
		fatal("CreateProcess", e)
	}
	say("PROC|pid=%d|cwd=%s\n", pi.DwProcessId, filepath.Dir(exe))

	dllU, _ := syscall.UTF16FromString(dll)
	size := uintptr(len(dllU) * 2)
	addr, _, e := procVirtualAllocEx.Call(uintptr(pi.HProcess), 0, size, memCommit|memReserve, pageReadWrite)
	if addr == 0 {
		failProc(&pi, "VirtualAllocEx", e)
	}
	var written uintptr
	r, _, e = procWriteProcessMemory.Call(uintptr(pi.HProcess), addr,
		uintptr(unsafe.Pointer(&dllU[0])), size, uintptr(unsafe.Pointer(&written)))
	if r == 0 {
		failProc(&pi, "WriteProcessMemory", e)
	}
	say("WRITE|addr=0x%x|bytes=%d\n", addr, written)
	// 2026-12-17 打点：旧 Rocket 在跑时两次卡在 WRITE 之后（无 INJECT / 无 ERR）——
	// 读码（F/2026-12-17_stale-rocket-inject-hang-readcode）说唯一可疑调用 = CreateRemoteThread。
	// STAGE|before_crt / CRT| / WAIT| / EC| 四行把卡点钉死到具体一步。
	say("STAGE|before_crt\n")

	// 2026-12-15 修：GetProcAddress 收的是 LPCSTR，原来传 UTF16 指针 = 字符串 "L" ⇒ 恒 127。
	// 改用 LazyDLL 直接解析出的 kernel32!LoadLibraryW 地址。
	loadLib := k32.NewProc("LoadLibraryW").Addr()
	if loadLib == 0 {
		failProc(&pi, "LoadLibraryW_addr", fmt.Errorf("not found"))
	}

	var tid uint32
	th, _, e := procCreateRemoteThread.Call(uintptr(pi.HProcess), 0, 0, loadLib, addr, 0, uintptr(unsafe.Pointer(&tid)))
	say("CRT|th=0x%x|tid=%d|err=%v\n", th, tid, e)
	if th == 0 {
		failProc(&pi, "CreateRemoteThread", e)
	}
	wr, _, werr := procWaitForSingleObject.Call(th, 8000)
	say("WAIT|rc=0x%x|err=%v\n", wr, werr)
	var ec uint32
	procGetExitCodeThread.Call(th, uintptr(unsafe.Pointer(&ec)))
	say("EC|%d\n", ec)
	if ec == 0 {
		// 远程线程退出码 0 = LoadLibraryW 失败（failProc 先收掉挂起的子进程再报）
		failProc(&pi, "LoadLibraryW_failed", fmt.Errorf("remote thread exit=0 dll=%s", dll))
	}
	procCloseHandle.Call(th)
	say("INJECT|thread=%d|waited=8000ms|loadlib=0x%x\n", tid, ec)

	// 放行主线程：3DMigoto 的 hook 已在挂起期间装好
	rt, _, e := procResumeThread.Call(uintptr(pi.HThread))
	if rt == 0xFFFFFFFF {
		failProc(&pi, "ResumeThread", e)
	}
	say("OK|pid=%d|dll=%s|t=%s\n", pi.DwProcessId, dll, time.Now().Format("15:04:05"))
	procCloseHandle.Call(uintptr(pi.HThread))
}
