import streamlit as st
import json, os, platform, subprocess, re, time, sys
import pandas as pd
from pathlib import Path
from shutil import which
from io import BytesIO

st.set_page_config(page_title="통합 도구", layout="wide", page_icon="🛠️")

st.title("🛠️ 통합 도구 모음")
st.markdown("---")

# 탭 생성 (3개)
tab1, tab2, tab3 = st.tabs(["📱 Quick Text Sender", "🗑️ FB Logout Cleaner", "📊 PerfDog 데이터 추출"])

# ============= 탭 1: Quick Text Sender =============
with tab1:
    st.header("Quick Text Sender")
    st.caption("🤖 Android: 자동 전송 | 🍎 iOS: 클립보드 복사")
    
    SLOTS = 10
    DATA_FILE = "quick_slots.json"
    IS_MAC = platform.system() == "Darwin"

    def run_cmd(cmd, input_text=None):
        try:
            p = subprocess.run(
                cmd,
                input=(input_text.encode("utf-8") if input_text is not None else None),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False
            )
            return p.returncode, p.stdout.decode(errors="ignore"), p.stderr.decode(errors="ignore")
        except FileNotFoundError:
            return 127, "", "Command not found"
        except Exception as e:
            return 1, "", str(e)

    def adb_escape_text(s: str) -> str:
        s = s.replace("\\", "\\\\").replace(" ", "%s")
        for ch in ['&','|',';','<','>','(',')','$','"',"'",'*','!','#','?']:
            s = s.replace(ch, '\\'+ch)
        return s

    def adb_list_devices():
        code, out, err = run_cmd(["adb", "devices"])
        if code != 0:
            return []
        devs = []
        for line in out.splitlines()[1:]:
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == "device":
                devs.append(parts[0])
        return devs

    def adb_send_text(serial: str, text: str):
        if not serial:
            devs = adb_list_devices()
            if not devs:
                return False
            serial = devs[0]
        payload = adb_escape_text(text)
        code, out, err = run_cmd(["adb", "-s", serial, "shell", "input", "text", payload])
        return code == 0

    def sim_list_booted():
        if not IS_MAC:
            return []
        code, out, err = run_cmd(["xcrun", "simctl", "list", "--json"])
        if code != 0:
            return []
        booted = []
        try:
            data = json.loads(out)
            for arr in data.get("devices", {}).values():
                for d in arr:
                    if d.get("state") == "Booted":
                        booted.append((d.get("name"), d.get("udid")))
        except:
            pass
        return booted

    def sim_pbcopy(udid: str, text: str):
        if not IS_MAC:
            return False
        code, out, err = run_cmd(["xcrun", "simctl", "pbcopy", udid], input_text=text)
        return code == 0

    def mac_cmd_v():
        code, out, err = run_cmd(["osascript", "-e",
                                  'tell application "System Events" to keystroke "v" using command down'])
        return code == 0

    def tidevice_list_devices():
        code, out, err = run_cmd(["tidevice", "list"])
        if code != 0:
            return []
        devices = []
        for line in out.splitlines():
            line = line.strip()
            if line and not line.startswith("List of") and not line.startswith("Total"):
                parts = line.split(None, 2)
                if len(parts) >= 1:
                    udid = parts[0]
                    name = parts[2] if len(parts) >= 3 else udid[:8]
                    devices.append((name, udid))
        return devices

    def mac_clipboard_copy(text: str):
        try:
            process = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
            process.communicate(text.encode('utf-8'))
            return True
        except:
            return False

    def load_slots():
        if not os.path.exists(DATA_FILE):
            return [""]*SLOTS
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) == SLOTS:
                    return data
        except:
            pass
        return [""]*SLOTS

    def save_slots(values):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(values, f, ensure_ascii=False, indent=2)

    if 'slots_left' not in st.session_state:
        st.session_state.slots_left = load_slots()
    if 'last_device_check_left' not in st.session_state:
        st.session_state.last_device_check_left = 0

    current_time = time.time()
    if current_time - st.session_state.last_device_check_left >= 3:
        st.session_state.android_devices_left = adb_list_devices()
        st.session_state.ios_devices_left = tidevice_list_devices()
        st.session_state.ios_sim_devices_left = sim_list_booted() if IS_MAC else []
        st.session_state.last_device_check_left = current_time
        st.rerun()

    st.markdown("**연결된 기기 (3초마다 자동 갱신):**")
    
    android_devs = st.session_state.get('android_devices_left', [])
    ios_devs = st.session_state.get('ios_devices_left', [])
    ios_sim_devs = st.session_state.get('ios_sim_devices_left', [])
    
    col_info1, col_info2 = st.columns(2)
    with col_info1:
        if android_devs:
            st.success(f"🤖 Android: {len(android_devs)}대")
            for dev in android_devs:
                st.caption(f"  • {dev}")
        else:
            st.info("🤖 Android: 없음")
    
    with col_info2:
        total_ios = len(ios_devs) + len(ios_sim_devs)
        if total_ios > 0:
            st.success(f"🍎 iOS: {total_ios}대")
            for name, udid in ios_devs:
                st.caption(f"  • {name} (실기기)")
            for name, udid in ios_sim_devs:
                st.caption(f"  • {name} (시뮬레이터)")
        else:
            st.info("🍎 iOS: 없음")

    st.markdown("**디바이스 지정 (선택사항):**")
    
    col_d1, col_d2 = st.columns([1, 2])
    with col_d1:
        st.write("Android serial:")
    with col_d2:
        android_serial_left = st.text_input("Android serial", key="serial_left", label_visibility="collapsed", placeholder="비워두면 자동")
    
    col_d3, col_d4, col_d5 = st.columns([1, 2, 1])
    with col_d3:
        st.write("iOS UDID:")
    with col_d4:
        ios_udid_left = st.text_input("iOS UDID", key="udid_left", label_visibility="collapsed", placeholder="비워두면 자동")
    with col_d5:
        auto_paste_left = st.checkbox("시뮬레이터 자동붙여넣기", key="paste_left")

    st.markdown("**텍스트 미리값 (숫자 1~0 눌러 전송):**")
    
    for i in range(SLOTS):
        row = i // 2
        col = i % 2
        
        if col == 0:
            col_l1, col_l2, col_l3, col_r1, col_r2, col_r3 = st.columns([0.5, 4, 1, 0.5, 4, 1])
        
        lab_num = 10 if i == 9 else (i + 1)
        
        def send_text_logic(text):
            if not text:
                return
            
            success = False
            message = ""
            
            if adb_send_text(android_serial_left, text):
                success = True
                message = "✅ Android에 전송 완료"
            elif IS_MAC:
                udid = ios_udid_left.strip()
                if not udid:
                    booted = sim_list_booted()
                    if booted:
                        udid = booted[0][1]
                if udid and sim_pbcopy(udid, text):
                    if auto_paste_left:
                        mac_cmd_v()
                    success = True
                    message = "✅ iOS Simulator 클립보드 복사 완료"
            
            if not success:
                ios_devs_list = tidevice_list_devices()
                if ios_devs_list:
                    if mac_clipboard_copy(text):
                        success = True
                        message = "📋 Mac 클립보드에 복사됨\n💡 iOS 기기에서 직접 붙여넣기 하세요"
            
            if not success and not android_devs and not ios_devs_list and not ios_sim_devs:
                message = "⚠️ 연결된 기기가 없습니다"
            
            if message:
                st.toast(message)
        
        if col == 0:
            with col_l1:
                st.write(f"{lab_num}")
            with col_l2:
                st.session_state.slots_left[i] = st.text_input(
                    f"slot_{i}",
                    value=st.session_state.slots_left[i],
                    key=f"slot_left_{i}",
                    label_visibility="collapsed"
                )
            with col_l3:
                if st.button("전송", key=f"send_left_{i}"):
                    text = st.session_state.slots_left[i].strip()
                    send_text_logic(text)
        else:
            with col_r1:
                st.write(f"{lab_num}")
            with col_r2:
                st.session_state.slots_left[i] = st.text_input(
                    f"slot_{i}",
                    value=st.session_state.slots_left[i],
                    key=f"slot_left_{i}",
                    label_visibility="collapsed"
                )
            with col_r3:
                if st.button("전송", key=f"send_left_{i}"):
                    text = st.session_state.slots_left[i].strip()
                    send_text_logic(text)

    col_save = st.columns([4, 1])
    with col_save[1]:
        if st.button("모든 슬롯 저장", key="save_left"):
            save_slots(st.session_state.slots_left)
            st.toast("✅ 슬롯 저장 완료")

    with st.expander("💡 iOS 실기기 사용 팁"):
        st.markdown("""
        **iOS 실기기는 자동 전송이 불가능합니다** (Apple 보안 정책)
        
        **사용 방법:**
        1. 전송 버튼 클릭 → Mac 클립보드에 복사됨
        2. iOS 기기에서 직접 붙여넣기
        
        **Universal Clipboard 활용:**
        - Mac과 iPhone 같은 Apple ID
        - Wi-Fi + Bluetooth 켜기
        """)

# ============= 탭 2: FB Logout Cleaner =============
with tab2:
    st.header("FB Logout Cleaner (Android-only)")
    
    FACEBOOK_PKGS = ["com.facebook.katana"]
    MESSENGER_PKGS = ["com.facebook.orca"]
    BROWSER_FAMILIES = {
        "Chrome": ["com.android.chrome", "com.chrome.beta", "com.chrome.dev", "com.chrome.canary"],
        "SamsungInternet": ["com.sec.android.app.sbrowser", "com.sec.android.app.sbrowser.beta"],
        "Firefox": ["org.mozilla.firefox", "org.mozilla.firefox_beta", "org.mozilla.fenix", "org.mozilla.focus"],
        "Opera": ["com.opera.browser", "com.opera.mini.native", "com.opera.touch"],
        "Edge": ["com.microsoft.emmx", "com.microsoft.emmx.beta", "com.microsoft.emmx.dev"],
        "Brave": ["com.brave.browser"],
        "Kiwi": ["com.kiwibrowser.browser"],
        "Whale": ["com.naver.whale"]
    }

    def run2(cmd):
        try:
            completed = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, shell=False)
            return completed.returncode, completed.stdout.strip()
        except Exception as e:
            return 1, f"ERROR: {e}"

    def log_right(msg):
        if 'logs_right' not in st.session_state:
            st.session_state.logs_right = []
        st.session_state.logs_right.append(msg)

    def detect_adb_right(adb_entry):
        adb_path = adb_entry.strip()
        if adb_path and Path(adb_path).exists():
            return adb_path
        return which("adb") or ""

    def list_devices_right(adb_path):
        if not adb_path or not Path(adb_path).exists():
            log_right("[ADB] adb 경로가 유효하지 않습니다.")
            return []
        code, out = run2([adb_path, "devices"])
        if code != 0:
            log_right("[ADB] adb devices 실패:\n" + out)
            return []
        devices = []
        added = 0
        for line in out.splitlines()[1:]:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                devices.append(parts[0])
                added += 1
            else:
                log_right(f"[ADB] 연결 상태 점검 필요: {line}")
        if added == 0:
            log_right("[ADB] 연결된 기기가 없습니다.")
        return devices

    def get_user_ids_right(adb_path, serial):
        out_all = []
        code, out = run2([adb_path, "-s", serial, "shell", "pm", "list", "users"])
        if code == 0 and out:
            out_all.append(out)
        code2, out2 = run2([adb_path, "-s", serial, "shell", "cmd", "user", "list"])
        if code2 == 0 and out2:
            out_all.append(out2)
        text = "\n".join(out_all)
        ids = set()
        for tok in re.findall(r"\b(\d+)\b", text):
            ids.add(tok)
        return sorted(ids, key=lambda x: int(x)) or ["0"]

    def package_exists_for_user_right(adb_path, serial, user_id, pkg):
        code, out = run2([adb_path, "-s", serial, "shell", "cmd", "package", "list", "packages", "--user", user_id, pkg])
        if code == 0 and ("package:" + pkg) in out:
            return True
        code2, out2 = run2([adb_path, "-s", serial, "shell", "pm", "list", "packages", "--user", user_id, pkg])
        return code2 == 0 and ("package:" + pkg) in out2

    def clear_pkg_for_user_right(adb_path, serial, user_id, pkg):
        code, out = run2([adb_path, "-s", serial, "shell", "pm", "clear", "--user", user_id, pkg])
        if code == 0:
            log_right(f"  - {serial} (user {user_id}): pm clear {pkg} => 완료")
            return True
        code2, out2 = run2([adb_path, "-s", serial, "shell", "pm", "clear", pkg])
        if code2 == 0:
            log_right(f"  - {serial} (user {user_id}): pm clear {pkg} (fallback) => 완료")
            return True
        log_right(f"  - {serial} (user {user_id}): pm clear {pkg} => 실패")
        return False

    def list_installed_apps_right(adb_path, serial):
        code, out = run2([adb_path, "-s", serial, "shell", "pm", "list", "packages", "-3"])
        if code != 0:
            log_right(f"[ADB] 앱 목록 조회 실패")
            return []
        apps = sorted([line.replace("package:", "") for line in out.splitlines() if line.strip()])
        log_right(f"[{serial}] 사용자 설치 앱 {len(apps)}개")
        return apps

    def get_connected_devices_right(adb_path):
        if not adb_path or not Path(adb_path).exists():
            return []
        code, out = run2([adb_path, "devices"])
        if code != 0 or not out:
            return []
        devs = []
        for line in out.splitlines()[1:]:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                devs.append(parts[0])
        return devs

    def get_foreground_package_right(adb_path, serial):
        code, out = run2([adb_path, "-s", serial, "shell", "dumpsys", "window", "windows"])
        if code == 0 and out:
            patterns = [
                r"mCurrentFocus=Window\{[^\}]*\s+([A-Za-z0-9._]+)/",
                r"mFocusedApp=.*\s+([A-Za-z0-9._]+)/",
            ]
            for pat in patterns:
                m = re.search(pat, out)
                if m:
                    pkg = m.group(1)
                    if not pkg.startswith("com.android.") and pkg not in ["android"]:
                        return pkg
        return ""

    def get_pkg_version_right(adb_path, serial, user_id, pkg):
        code, out = run2([adb_path, "-s", serial, "shell", "dumpsys", "package", pkg])
        if code != 0 or not out:
            return "", ""
        vname = ""
        vcode = ""
        m_code = re.search(r"\bversionCode=(\d+)", out)
        if m_code:
            vcode = m_code.group(1)
        m_name = re.search(r"\bversionName=([^\s]+)", out)
        if m_name:
            vname = m_name.group(1)
        return vname, vcode

    if 'fixed_packages_right' not in st.session_state:
        st.session_state.fixed_packages_right = []
    if 'selection_locked_right' not in st.session_state:
        st.session_state.selection_locked_right = False
    if 'logs_right' not in st.session_state:
        st.session_state.logs_right = []

    st.markdown("**ADB 설정:**")
    col_adb1, col_adb2 = st.columns([1, 4])
    with col_adb1:
        st.write("adb 경로:")
    with col_adb2:
        adb_path_right = st.text_input("adb 경로", value=which("adb") or "", key="adb_right", label_visibility="collapsed")
    
    col_btn1, col_btn2 = st.columns(2)
    with col_btn1:
        if st.button("자동 감지", key="detect_right"):
            path = which("adb") or ""
            if path:
                st.session_state.adb_right = path
                st.info(f"감지된 adb: {path}")
            else:
                st.warning("PATH에서 adb를 찾지 못했습니다.")

    st.markdown("**연결된 Android 기기 (3초마다 자동 갱신):**")
    
    if 'devices_list_right' not in st.session_state:
        st.session_state.devices_list_right = []
    if 'last_refresh_time_right' not in st.session_state:
        st.session_state.last_refresh_time_right = 0
    
    current_time = time.time()
    if current_time - st.session_state.last_refresh_time_right >= 3:
        if adb_path_right:
            st.session_state.devices_list_right = list_devices_right(detect_adb_right(adb_path_right))
            st.session_state.last_refresh_time_right = current_time
            st.rerun()
    
    col_dev1, col_dev2 = st.columns(2)
    with col_dev1:
        if st.button("수동 새로고침", key="refresh_right"):
            st.session_state.logs_right = []
            if adb_path_right:
                st.session_state.devices_list_right = list_devices_right(detect_adb_right(adb_path_right))
                st.session_state.last_refresh_time_right = time.time()
            st.rerun()
    
    with col_dev2:
        if st.button("실행 중 앱 버전 표시", key="show_ver_right"):
            st.session_state.logs_right = []
            adb_path = detect_adb_right(adb_path_right)
            if not adb_path:
                log_right("[ADB] adb 실행 파일을 찾을 수 없습니다.")
            else:
                sel_devices = st.session_state.get('devices_selected_right', [])
                target_serials = sel_devices if sel_devices else get_connected_devices_right(adb_path)
                
                for serial in target_serials:
                    log_right(f"[{serial}] 전면 앱 감지 중...")
                    pkg = get_foreground_package_right(adb_path, serial)
                    if not pkg:
                        log_right(f"[{serial}] ❌ 전면 앱을 감지하지 못했습니다.")
                    else:
                        user_ids = get_user_ids_right(adb_path, serial)
                        uid = user_ids[0] if user_ids else "0"
                        vname, vcode = get_pkg_version_right(adb_path, serial, uid, pkg)
                        if not vname and not vcode:
                            log_right(f"[{serial}] 📱 현재 앱: {pkg}")
                        else:
                            info = []
                            if vname: info.append(f"v{vname}")
                            if vcode: info.append(f"빌드:{vcode}")
                            log_right(f"[{serial}] 📱 현재 앱: {pkg} ({', '.join(info)})")

    if st.session_state.devices_list_right:
        st.session_state.devices_selected_right = st.multiselect(
            "기기 선택:",
            st.session_state.devices_list_right,
            key="devices_multi_right",
            label_visibility="collapsed"
        )
    else:
        st.info("ADB 경로를 설정하면 자동으로 기기를 검색합니다.")

    st.markdown("**설치된 앱 목록:**")
    
    col_app1, col_app2, col_app3 = st.columns(3)
    with col_app1:
        if st.button("앱 목록 불러오기", key="load_apps_right"):
            if st.session_state.selection_locked_right:
                st.info("앱 선택은 이미 고정되었습니다.")
            else:
                adb_path = detect_adb_right(adb_path_right)
                if not adb_path:
                    st.error("adb 실행 파일을 찾을 수 없습니다.")
                elif not st.session_state.get('devices_selected_right'):
                    st.warning("기기를 1대 선택하세요.")
                else:
                    serial = st.session_state.devices_selected_right[0]
                    apps = list_installed_apps_right(adb_path, serial)
                    st.session_state.available_apps_right = apps
    
    with col_app2:
        if st.button("선택 고정", key="fix_selection_right"):
            if st.session_state.selection_locked_right:
                st.info("이미 고정되었습니다.")
            elif 'apps_selected_right' not in st.session_state or not st.session_state.apps_selected_right:
                st.warning("앱을 한 개 이상 선택하세요.")
            else:
                st.session_state.fixed_packages_right = st.session_state.apps_selected_right[:]
                st.session_state.selection_locked_right = True
                log_right("고정된 패키지: " + ", ".join(st.session_state.fixed_packages_right))
                st.success("앱 선택 고정됨!")
    
    with col_app3:
        if st.button("선택 초기화", key="reset_selection_right"):
            st.session_state.fixed_packages_right = []
            st.session_state.selection_locked_right = False
            st.session_state.available_apps_right = []
            log_right("앱 선택 해제")
            st.rerun()

    if st.session_state.selection_locked_right:
        st.info(f"고정: {', '.join(st.session_state.fixed_packages_right)}")
    elif 'available_apps_right' in st.session_state and st.session_state.available_apps_right:
        st.session_state.apps_selected_right = st.multiselect(
            "앱 선택:",
            st.session_state.available_apps_right,
            key="apps_multi_right",
            label_visibility="collapsed"
        )

    st.markdown("**초기화 옵션:**")
    var_fb_right = st.checkbox("Facebook 앱 데이터 삭제", value=True, key="fb_check_right")
    var_ms_right = st.checkbox("Messenger 데이터 삭제", value=True, key="ms_check_right")
    var_browsers_right = st.checkbox("브라우저 데이터 삭제", value=True, key="br_check_right")

    if st.button("완전 초기화 실행", key="exec_cleanup_right"):
        adb_path = detect_adb_right(adb_path_right)
        if not adb_path:
            st.error("adb 실행 파일을 찾을 수 없습니다.")
        elif not st.session_state.get('devices_selected_right'):
            st.warning("하나 이상의 기기를 선택하세요.")
        else:
            st.session_state.logs_right = []
            for serial in st.session_state.devices_selected_right:
                log_right(f">>> [{serial}] 초기화 시작")
                user_ids = get_user_ids_right(adb_path, serial)
                log_right(f"  - 사용자 IDs: {', '.join(user_ids)}")

                for pkg in st.session_state.fixed_packages_right:
                    for uid in user_ids:
                        if package_exists_for_user_right(adb_path, serial, uid, pkg):
                            clear_pkg_for_user_right(adb_path, serial, uid, pkg)

                if var_fb_right:
                    for uid in user_ids:
                        for pkg in FACEBOOK_PKGS:
                            if package_exists_for_user_right(adb_path, serial, uid, pkg):
                                clear_pkg_for_user_right(adb_path, serial, uid, pkg)
                if var_ms_right:
                    for uid in user_ids:
                        for pkg in MESSENGER_PKGS:
                            if package_exists_for_user_right(adb_path, serial, uid, pkg):
                                clear_pkg_for_user_right(adb_path, serial, uid, pkg)

                if var_browsers_right:
                    for fam, pkgs in BROWSER_FAMILIES.items():
                        for pkg in pkgs:
                            for uid in user_ids:
                                if package_exists_for_user_right(adb_path, serial, uid, pkg):
                                    clear_pkg_for_user_right(adb_path, serial, uid, pkg)

                log_right(f">>> [{serial}] 완료 ✅")

    st.caption("⚠️ pm clear는 앱의 모든 로컬 데이터를 삭제합니다.")

    if st.session_state.logs_right:
        st.text_area("로그:", "\n".join(st.session_state.logs_right), height=250, key="logs_area_right")

# ============= 탭 3: PerfDog 데이터 추출 =============
with tab3:
    st.header("📊 PerfDog 모델명 대량 추출기")
    st.caption("PyQt GUI 프로그램을 실행하여 Excel 파일에서 디바이스 정보를 추출합니다")
    
    st.markdown("### 📋 기능")
    st.info("""
    ✅ 폴더 선택으로 여러 파일 일괄 처리
    ✅ 디바이스 정보 자동 추출 (모델명, CPU, GPU, RAM, OS)
    ✅ C1 데이터 (앱 버전) 추출
    ✅ 실시간 진행 상태 표시
    ✅ CSV로 결과 저장
    """)
    
    try:
        import PyQt5
        pyqt_installed = True
        st.success("✅ PyQt5 설치됨")
    except ImportError:
        pyqt_installed = False
        st.error("❌ PyQt5 미설치")
        st.code("pip install PyQt5 pandas openpyxl", language="bash")
    
    if st.button("🖥️ PerfDog 추출기 GUI 실행", key="launch_perfdog_gui", type="primary", use_container_width=True, disabled=not pyqt_installed):
        
        script_path = "perfdog_extractor.py"
        
        perfdog_gui_code = """# -*- coding: utf-8 -*-
import sys
import os
import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel, QPushButton,
    QFileDialog, QTextEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QHBoxLayout
)
from PyQt5.QtCore import Qt

DEVICE_MODEL_MAP = {
    'iPhone10,1': 'iPhone 8', 'iPhone10,2': 'iPhone 8 Plus',
    'iPhone10,3': 'iPhone X', 'iPhone10,4': 'iPhone 8',
    'iPhone10,5': 'iPhone 8 Plus', 'iPhone10,6': 'iPhone X',
    'iPhone11,2': 'iPhone XS', 'iPhone11,4': 'iPhone XS Max',
    'iPhone11,6': 'iPhone XS Max', 'iPhone11,8': 'iPhone XR',
    'iPhone12,1': 'iPhone 11', 'iPhone12,3': 'iPhone 11 Pro',
    'iPhone12,5': 'iPhone 11 Pro Max', 'iPhone12,8': 'iPhone SE (2nd gen)',
    'iPhone13,1': 'iPhone 12 mini', 'iPhone13,2': 'iPhone 12',
    'iPhone13,3': 'iPhone 12 Pro', 'iPhone13,4': 'iPhone 12 Pro Max',
    'iPhone14,2': 'iPhone 13 Pro', 'iPhone14,3': 'iPhone 13 Pro Max',
    'iPhone14,4': 'iPhone 13 mini', 'iPhone14,5': 'iPhone 13',
    'iPhone14,6': 'iPhone SE (3rd gen)', 'iPhone14,7': 'iPhone 14',
    'iPhone14,8': 'iPhone 14 Plus', 'iPhone15,2': 'iPhone 14 Pro',
    'iPhone15,3': 'iPhone 14 Pro Max', 'iPhone15,4': 'iPhone 15',
    'iPhone15,5': 'iPhone 15 Plus', 'iPhone16,1': 'iPhone 15 Pro',
    'iPhone16,2': 'iPhone 15 Pro Max', 'iPhone17,1': 'iPhone 16 Pro',
    'iPhone17,2': 'iPhone 16 Pro Max', 'iPhone17,3': 'iPhone 16',
    'iPhone17,4': 'iPhone 16 Plus',
    'RMX5085': 'Realme GT 7 Pro', 'RMX3031': 'Realme GT',
    'RMX3310': 'Realme GT 2 Pro', 'RMX3663': 'Realme GT Neo 3',
    'RMX3630': 'Realme GT Neo 5', 'RMX3700': 'Realme GT 5',
    'RMX3933': 'Realme 11 Pro+', 'RMX3774': 'Realme 12 Pro+',
}

def get_model_name(device_code: str) -> str:
    if not device_code or device_code in ['nan', 'None', '']:
        return 'Unknown'
    device_code = str(device_code).strip()
    if device_code in DEVICE_MODEL_MAP:
        return DEVICE_MODEL_MAP[device_code]
    if device_code.startswith('iPhone'):
        return f'iPhone ({device_code})'
    elif device_code.startswith('RMX'):
        return f'Realme {device_code}'
    elif device_code.startswith('SM-'):
        return f'Samsung Galaxy {device_code}'
    return device_code

def extract_device_info_from_file(filepath: str) -> dict:
    try:
        df_all = pd.read_excel(filepath, sheet_name="all", header=None)
        result = {
            'filename': os.path.basename(filepath),
            'device_name': None, 'device_type': None, 'product_type': None,
            'model_name': None, 'platform': None, 'cpu_type': None,
            'gpu_type': None, 'ram_size': None, 'os_version': None, 'c1_data': None
        }
        
        if len(df_all.columns) > 2:
            c1_value = df_all.iat[0, 2]
            if pd.notna(c1_value):
                result['c1_data'] = str(c1_value).strip()
        
        deviceinfo_row = None
        for i in range(min(30, len(df_all))):
            cell_value = str(df_all.iat[i, 0]).strip().lower()
            if cell_value == "deviceinfo":
                deviceinfo_row = i
                break
        
        if deviceinfo_row is None:
            return result
        
        headers = df_all.iloc[deviceinfo_row + 1].tolist()
        values = df_all.iloc[deviceinfo_row + 2].tolist()
        
        for idx, header in enumerate(headers):
            if idx >= len(values):
                break
            header_str = str(header).strip()
            value = str(values[idx]).strip()
            if value in ['nan', 'None', '']:
                continue
            
            if header_str == "Device Name":
                result['device_name'] = value
            elif header_str == "Device Type":
                result['device_type'] = value
            elif header_str == "Product Type":
                result['product_type'] = value
            elif header_str == "CPU Type":
                result['cpu_type'] = value
            elif header_str == "GPU Type":
                result['gpu_type'] = value
            elif header_str == "Ram Size":
                result['ram_size'] = value
            elif header_str == "OS":
                result['os_version'] = value
        
        if result['product_type']:
            result['platform'] = 'iOS'
            result['model_name'] = get_model_name(result['product_type'])
        elif result['device_type']:
            result['platform'] = 'Android'
            result['model_name'] = get_model_name(result['device_type'])
        elif result['device_name']:
            result['model_name'] = get_model_name(result['device_name'])
            if result['device_name'].startswith('iPhone'):
                result['platform'] = 'iOS'
            else:
                result['platform'] = 'Android'
        
        return result
    except Exception as e:
        return {
            'filename': os.path.basename(filepath),
            'device_name': f'Error: {str(e)}',
            'device_type': None, 'product_type': None, 'model_name': None,
            'platform': None, 'cpu_type': None, 'gpu_type': None,
            'ram_size': None, 'os_version': None, 'c1_data': None
        }

class PerfDogDeviceExtractorGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PerfDog 모델명 대량 추출기")
        self.setGeometry(300, 100, 1300, 700)
        self.folder_path = ""
        self.extracted_data = []
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout()
        top_layout = QHBoxLayout()
        
        self.folder_btn = QPushButton("📁 폴더 선택")
        self.folder_btn.clicked.connect(self.select_folder)
        self.folder_btn.setStyleSheet(\"\"\"
            QPushButton {
                background-color: #4CAF50; color: white;
                padding: 10px; font-size: 14px; border-radius: 5px;
            }
            QPushButton:hover { background-color: #45a049; }
        \"\"\")
        
        self.export_btn = QPushButton("💾 CSV 저장")
        self.export_btn.clicked.connect(self.export_csv)
        self.export_btn.setEnabled(False)
        self.export_btn.setStyleSheet(\"\"\"
            QPushButton {
                background-color: #2196F3; color: white;
                padding: 10px; font-size: 14px; border-radius: 5px;
            }
            QPushButton:hover { background-color: #0b7dda; }
            QPushButton:disabled { background-color: #cccccc; }
        \"\"\")
        
        self.folder_label = QLabel("선택된 폴더: 없음")
        self.folder_label.setStyleSheet("font-size: 12px; padding: 10px;")
        
        top_layout.addWidget(self.folder_btn)
        top_layout.addWidget(self.export_btn)
        top_layout.addWidget(self.folder_label)
        top_layout.addStretch()
        
        self.table = QTableWidget()
        self.table.setColumnCount(10)
        self.table.setHorizontalHeaderLabels([
            "파일명", "C1 데이터", "모델명", "디바이스 코드", "플랫폼",
            "CPU", "GPU", "RAM", "OS", "상태"
        ])
        
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(\"\"\"
            QTableWidget { gridline-color: #d0d0d0; font-size: 12px; }
            QHeaderView::section {
                background-color: #f0f0f0; padding: 8px;
                border: 1px solid #d0d0d0; font-weight: bold;
            }
        \"\"\")
        
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(150)
        self.log.setStyleSheet(\"\"\"
            QTextEdit {
                background-color: #2b2b2b; color: #00ff00;
                font-family: Consolas, Monaco, monospace;
                font-size: 11px; padding: 5px;
            }
        \"\"\")
        
        layout.addLayout(top_layout)
        layout.addWidget(QLabel("추출된 디바이스 정보:"))
        layout.addWidget(self.table)
        layout.addWidget(QLabel("로그:"))
        layout.addWidget(self.log)
        
        self.setLayout(layout)
    
    def log_message(self, msg: str):
        self.log.append(msg)
        self.log.verticalScrollBar().setValue(
            self.log.verticalScrollBar().maximum()
        )
        QApplication.processEvents()
    
    def select_folder(self):
        path = QFileDialog.getExistingDirectory(self, "PerfDog Excel 폴더 선택")
        if path:
            self.folder_path = path
            self.folder_label.setText(f"선택된 폴더: {path}")
            self.process_files()
    
    def process_files(self):
        self.log.clear()
        self.table.setRowCount(0)
        self.extracted_data = []
        
        self.log_message(f"📂 폴더 스캔 중: {self.folder_path}")
        
        files = [
            os.path.join(self.folder_path, f)
            for f in os.listdir(self.folder_path)
            if f.lower().endswith(('.xlsx', '.xls')) and not f.startswith('~$')
        ]
        
        if not files:
            self.log_message("❌ Excel 파일을 찾을 수 없습니다.")
            return
        
        self.log_message(f"✅ {len(files)}개의 파일 발견")
        self.log_message("=" * 60)
        
        for i, filepath in enumerate(files, 1):
            filename = os.path.basename(filepath)
            self.log_message(f"[{i}/{len(files)}] 처리 중: {filename}")
            
            try:
                info = extract_device_info_from_file(filepath)
                self.extracted_data.append(info)
                
                row = self.table.rowCount()
                self.table.insertRow(row)
                
                device_code = info['product_type'] or info['device_type'] or info['device_name']
                
                self.table.setItem(row, 0, QTableWidgetItem(info['filename']))
                self.table.setItem(row, 1, QTableWidgetItem(info['c1_data'] or '-'))
                self.table.setItem(row, 2, QTableWidgetItem(info['model_name'] or 'Unknown'))
                self.table.setItem(row, 3, QTableWidgetItem(device_code or 'Unknown'))
                self.table.setItem(row, 4, QTableWidgetItem(info['platform'] or 'Unknown'))
                self.table.setItem(row, 5, QTableWidgetItem(info['cpu_type'] or '-'))
                self.table.setItem(row, 6, QTableWidgetItem(info['gpu_type'] or '-'))
                self.table.setItem(row, 7, QTableWidgetItem(info['ram_size'] or '-'))
                self.table.setItem(row, 8, QTableWidgetItem(str(info['os_version']) or '-'))
                
                status_item = QTableWidgetItem("✅ 완료")
                status_item.setForeground(Qt.darkGreen)
                self.table.setItem(row, 9, status_item)
                
                self.log_message(f"   ✓ C1: {info['c1_data']}, 모델명: {info['model_name']}")
                
            except Exception as e:
                self.log_message(f"   ✗ 오류: {str(e)}")
                
                row = self.table.rowCount()
                self.table.insertRow(row)
                self.table.setItem(row, 0, QTableWidgetItem(filename))
                
                status_item = QTableWidgetItem(f"❌ 오류: {str(e)}")
                status_item.setForeground(Qt.red)
                self.table.setItem(row, 9, status_item)
        
        self.log_message("=" * 60)
        self.log_message(f"🎉 작업 완료! 총 {len(self.extracted_data)}개 처리됨")
        
        self.table.resizeColumnsToContents()
        
        if self.extracted_data:
            self.export_btn.setEnabled(True)
    
    def export_csv(self):
        if not self.extracted_data:
            return
        
        save_path, _ = QFileDialog.getSaveFileName(
            self, "CSV 저장", "device_info.csv", "CSV Files (*.csv)"
        )
        
        if save_path:
            try:
                df = pd.DataFrame(self.extracted_data)
                
                columns = [
                    'filename', 'c1_data', 'model_name', 'device_name', 'device_type',
                    'product_type', 'platform', 'cpu_type', 'gpu_type',
                    'ram_size', 'os_version'
                ]
                df = df[columns]
                
                df.columns = [
                    '파일명', 'C1 데이터', '모델명', '디바이스명', 'Device Type',
                    'Product Type', '플랫폼', 'CPU', 'GPU', 'RAM', 'OS 버전'
                ]
                
                df.to_csv(save_path, index=False, encoding='utf-8-sig')
                self.log_message(f"💾 CSV 저장 완료: {save_path}")
                
            except Exception as e:
                self.log_message(f"❌ CSV 저장 오류: {str(e)}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = PerfDogDeviceExtractorGUI()
    window.show()
    sys.exit(app.exec_())
"""
        
        try:
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(perfdog_gui_code)
            
            st.success(f"✅ 스크립트 생성: {script_path}")
            
            python_exe = sys.executable
            
            if platform.system() == "Windows":
                pythonw = python_exe.replace("python.exe", "pythonw.exe")
                if os.path.exists(pythonw):
                    python_exe = pythonw
            
            st.info(f"🐍 Python: {python_exe}")
            
            if platform.system() == "Windows":
                CREATE_NO_WINDOW = 0x08000000
                process = subprocess.Popen(
                    [python_exe, script_path],
                    creationflags=CREATE_NO_WINDOW,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
            else:
                process = subprocess.Popen(
                    [python_exe, script_path],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
            
            st.success("✅ GUI 실행됨!")
            
            if platform.system() == "Windows":
                st.info("💡 작업 표시줄 확인")
            else:
                st.info("💡 Dock 확인")
            
            with st.expander("🔍 디버그"):
                st.text(f"OS: {platform.system()}")
                st.text(f"Python: {python_exe}")
                st.text(f"PID: {process.pid}")
                
                time.sleep(1.5)
                if process.poll() is not None:
                    stdout, stderr = process.communicate()
                    st.error("❌ 실행 실패")
                    if stderr:
                        st.code(stderr.decode() if isinstance(stderr, bytes) else stderr)
                else:
                    st.success("✅ 실행 중")
            
        except Exception as e:
            st.error(f"❌ 오류: {str(e)}")
            import traceback
            st.code(traceback.format_exc())
    
    with st.expander("🔧 수동 실행"):
        if platform.system() == "Windows":
            st.code("python perfdog_extractor.py")
        else:
            st.code("python3 perfdog_extractor.py")
        st.code("pip install PyQt5 pandas openpyxl")