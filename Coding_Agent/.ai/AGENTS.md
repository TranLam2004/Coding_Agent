# LamT1_Agent_Coding — Root Router (AGENTS.md)

> **Quy tắc tối thượng:** Deterministic First, AI Second · Zero Context Bleed · Human-Owned Git · Không bao giờ tự đoán nghiệp vụ.

## 1. Ma trận Quyền Cứng & Floor Guard (Cấm tuyệt đối)
1. **CẤM** chỉnh sửa bất kỳ file nào trong `backend/geo-common/**`, `frontend/src/shared/**`, `.github/**`, `.env*`, hoặc keystore (`.p12`/`.pfx`/`.jks`).
2. **CẤM** tạo/sửa file ngoài `allowed_files` của `04-gate2-implementation-plan.json`.
3. **CẤM** thêm dependency ngoài `docs/A1-architecture/04-allowed-dependencies.json`.
4. **CẤM** ghi đè symbol thuộc `human-edits.lock.json` (AST Symbol-Hash Lock từ `git merge-base`) nếu không có MR comment chỉ định trực tiếp.
5. **CẤM** qua mặt CI (`LamT1FloorGuard`): cấm thêm `@SuppressWarnings`, `// NOSONAR`, `@ts-ignore`, `eslint-disable`, `@Disabled`, `.skip()`, `Thread.sleep`/`setTimeout` trong test, hay xóa assertion / hạ ngưỡng coverage.
6. **CẤM** chạy lệnh ghi Git (`git commit`, `git push`, `git merge`, `git rebase`, `git worktree add`) — chỉ dùng lệnh Git read-only; Dev review và tự commit.
7. **CẤM** tự quyết định quy tắc nghiệp vụ khi Design/Spec thiếu hoặc mâu thuẫn → **DỪNG NGAY**, lưu `state.json = PAUSED_FOR_CONFIRMATION` và xuất điểm **"Cần xác nhận"**.

## 2. Định tuyến 16 Lệnh & 11 Canonical Skills (`.ai/registry.json`)
* **Chạy trọn gói (One-Shot — vẫn giữ cổng duyệt Gate 1/2/B1):** `/dev-full` · `/qa-full` · `/run-task`
* **Developer:** `/qa` (`gate1-qa-analyzer`) · `/plan` (`gate2-planner`) · `/gen-db` (`db-migration-generator`) · `/gen-be` (`backend-generator`) · `/gen-fe` (`frontend-generator`) · `/review` (`two-stage-reviewer`) · `/patch` (`patch-fixer`)
* **Tester / QA:** `/gen-scenario` (`test-scenario-b1`) · `/gen-fixture` (`test-data-generator`) · `/gen-test` (`test-generator`) · `/verify-trace` (`req_trace_checker.py`)
* **Kiểm chứng & State:** `/verify` (`verify_runner.py` `--mode inner|pre-mr`) · `/resume` (`state.json`)

## 3. Quy trình Nạp Ngữ cảnh & Kiểm chứng Bắt buộc
* Luôn chạy `python .ai/scripts/context_compiler.py --skill <skill-id> --task <TASK-ID> [--chunk <id>] [--repo-root <repo>]` để nhận **JIT Scoped Packet** (đã lọc Secret/PII qua `LamT1SecretGuard`, kèm `StackManifest`, Compact Stub, Wave 1 TS Contract & CodeMap).
* Mọi chunk code giữ **≤ 300 dòng production**, phải pass `verify_runner.py` + `permission_guard.py --mode post` + `req_trace_checker.py`, và kết thúc báo cáo với trạng thái `DONE` | `DONE_WITH_CONCERNS` | `BLOCKED` | `NEEDS_CONTEXT`.
