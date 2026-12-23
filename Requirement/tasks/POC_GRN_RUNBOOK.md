# Hướng Dẫn Chạy POC — Bộ Design 3 Màn Hình Nhập Kho & Tồn Kho (`SCR-GRN-001` → `SCR-GRN-003`)

> Bộ Design POC này được tổ chức đúng thực tế **mỗi màn hình 1 bộ Design riêng**, dùng chung các bảng master đã có (`customers`, `warehouses`, `products`) và không làm ảnh hưởng `TASK-2026-042`, `TASK-2026-045` hay tài liệu dự án gốc.

## 0. Chạy Trực Tiếp Trên Khung Chat Antigravity (Mode A Native — Khuyên Dùng)

Workspace `C:\Users\User\Downloads\GEO\GEO` đã được gắn trực tiếp với Antigravity qua:
- `.agents/skills.json` — tự động nạp đủ 11 `SKILL.md` (`v2.0.0`) từ `Coding_Agent/.ai/skills/` (không nhân bản file).
- `AGENTS.md` — bảng định tuyến 16 lệnh + giao thức chạy 5 bước chuẩn `LamT1_Agent_Coding` (V2.1).
- `.agents/hooks.json` (`lamt1-pre-tool-guard`) — tự động kiểm tra trước mọi lệnh `run_command` và thao tác ghi/sửa file (chặn lệnh ghi Git, `Thiet_Ket_Ai_Agent/Requirement .md`, `Requirement/.ai`, `backend/geo-common/`, `frontend/src/shared/`, `.github/`, `.env*`, và keystore).

> **Lưu ý quan trọng về cách gọi lệnh trong Antigravity:**
> - Hãy mở một **phiên chat Antigravity mới** tại workspace `C:\Users\User\Downloads\GEO\GEO` để Antigravity nạp mới `.agents/skills.json`, `AGENTS.md`, và `.agents/hooks.json`.
> - **Antigravity không có menu autocomplete cho slash command tùy chỉnh** như `/qa`, `/gen-db`, `/gen-be`, `/gen-fe`, `/review`, `/gen-test`, `/verify`... (menu `/` của Antigravity chỉ chứa lệnh built-in như `/plan`, `/goal`, `/compact`, `/browser`, `/learn`, `/boost`...).
> - Trong thực tế trên Antigravity, các skill được gọi bằng **prompt tiếng Việt tự nhiên (kèm tên skill)** — `AGENTS.md` sẽ tự định tuyến sang đúng `SKILL.md` và script CLI tương ứng. *(Tuyệt đối không gõ `/plan` đứng riêng vì sẽ bật Plan Mode mặc định của Antigravity.)*

### Prompt Thực Tế Để Copy-Paste Vào Khung Chat Antigravity

**Màn hình 1: `SCR-GRN-001` (Chạy từng bước đầy đủ Gate 1 → Wave 3, gồm cả Gen UT / Gen IT / Chạy Test)**
```text
# Gate 1 — Phân tích đặc tả & câu hỏi mở (skill: gate1-qa-analyzer)
Dùng skill gate1-qa-analyzer phân tích Gate 1 cho task SCR-GRN-001

# Gate 2 — Chia chunk <= 300 LOC & chờ duyệt (skill: gate2-planner)
Dùng skill gate2-planner lập kế hoạch Gate 2 cho task SCR-GRN-001

# Wave 1 — DB Migration + TS Client 0-token (skill: db-migration-generator)
Dùng skill db-migration-generator chạy Wave 1 cho task SCR-GRN-001

# Wave 1 (QA) — Kịch bản B1 & Fixture (skill: test-scenario-b1, test-data-generator)
Dùng skill test-scenario-b1 tạo kịch bản B1 cho task SCR-GRN-001
Dùng skill test-data-generator tạo test fixture cho task SCR-GRN-001

# Wave 2 — Code + Gen UT theo từng chunk:
Dùng skill backend-generator implement BE + Unit Test (Mockito) cho task SCR-GRN-001
Dùng skill frontend-generator implement FE + Component Unit Test cho task SCR-GRN-001

# Wave 3 — Review + Gen IT/Screen Test + Trace + Chạy Test thật:
Dùng skill two-stage-reviewer review độc lập task SCR-GRN-001
Dùng skill test-generator tạo Integration Test (Testcontainers) + FE Screen Test cho task SCR-GRN-001
Chạy req_trace_checker.py kiểm tra độ phủ [REQ-ID] cho task SCR-GRN-001
Chạy verify_runner.py (inner + pre-mr) và permission_guard.py --mode post cho task SCR-GRN-001
```

> **Phân tách rõ UT / IT / Chạy Test:**
> - **Gen UT:** tự động sinh ngay trong `backend-generator` (`*ServiceTest.java` Mockito TDD) và `frontend-generator` (Component `*.test.tsx`).
> - **Gen IT & Screen Test:** chạy `test-generator` sau khi có code BE + FE (`*ControllerIT.java` Testcontainers Postgres 16 + FE Screen Test Vitest/RTL/MSW + lấp gap kịch bản B1).
> - **Chạy Test thật:** `verify_runner.py` tự động gọi các lệnh build/test khai báo trong `Coding_Agent/.ai/repos.json` (`mvnw test -Dtest=*Test,*ArchTest`, `mvnw verify -Dtest=*IT`, `npm run test -- --run`) kèm Lint, Static Scanner, SQL Guard và Permission Guard.
> - **Kiểm tra phủ nghiệp vụ:** `req_trace_checker.py` kiểm tra 100% `[REQ-ID]` đã có Code & Test tương ứng.

**Màn hình 2: `SCR-GRN-002` (Test Gate 1 Stop-and-Ask, nối tiếp & chạy trọn quy trình không có DB mới)**
```text
# 1. Dừng ở Gate 1 (chưa có 03-gate1-qa-resolved.md -> dừng ở PAUSED_FOR_CONFIRMATION)
Dùng skill gate1-qa-analyzer phân tích Gate 1 cho task SCR-GRN-002

# 2. Sau khi chốt Q&A và lưu thành 03-gate1-qa-resolved.md -> nối tiếp từ điểm dừng
Resume task SCR-GRN-002 từ state.json rồi tiếp tục bước tiếp theo
Dùng skill gate2-planner lập kế hoạch Gate 2 cho task SCR-GRN-002
Dùng skill db-migration-generator chạy Wave 1 cho task SCR-GRN-002 (tự bỏ qua SQL, chỉ sinh TS Client)

# 3. Chạy tiếp đủ các bước Wave 1 QA -> Wave 2 -> Wave 3:
Dùng skill test-scenario-b1 tạo kịch bản B1 cho task SCR-GRN-002
Dùng skill test-data-generator tạo test fixture cho task SCR-GRN-002
Dùng skill backend-generator implement BE + Unit Test (Mockito) cho task SCR-GRN-002
Dùng skill frontend-generator implement FE + Component Unit Test cho task SCR-GRN-002
Dùng skill two-stage-reviewer review độc lập task SCR-GRN-002
Dùng skill test-generator tạo Integration Test (Testcontainers) + FE Screen Test cho task SCR-GRN-002
Chạy req_trace_checker.py kiểm tra độ phủ [REQ-ID] cho task SCR-GRN-002
Chạy verify_runner.py (inner + pre-mr) và permission_guard.py --mode post cho task SCR-GRN-002
```

**Màn hình 3: `SCR-GRN-003` (Chạy gộp Dev & QA pipeline — đã bao gồm đủ mọi bước)**
```text
# Chạy gộp luồng Dev: gate1-qa-analyzer -> gate2-planner (dừng duyệt) -> db-migration-generator -> backend-generator & frontend-generator -> verify inner -> two-stage-reviewer
Chạy luồng dev-full cho task SCR-GRN-003

# Chạy gộp luồng QA: test-scenario-b1 (dừng duyệt) -> test-data-generator -> test-generator -> req_trace_checker -> verify pre-mr -> output-report.md
Chạy luồng qa-full cho task SCR-GRN-003

# (Hoặc gộp cả hai trong 1 câu: "Chạy trọn gói run-task cho task SCR-GRN-003")
```

> **Lưu ý Human Gate khi chạy gộp:** Ở mỗi điểm dừng (Gate 2 Plan, B1 Scenario), Agent sẽ tạm dừng để bạn duyệt; chỉ cần trả lời `"Tôi duyệt, resume task SCR-GRN-003 chạy tiếp"` để sang bước sau.

---

## 1. Tổng quan 3 Màn Hình & Điểm Test Nổi Bật

| Thứ tự | Screen ID / Thư mục | Nghiệp vụ | Rủi ro | Có DB mới? | Điểm POC đặc biệt |
| :---: | --- | --- | :---: | :---: | --- |
| **1** | `SCR-GRN-001` (`SCR-GRN-001-list/`) | Danh sách Phiếu nhập kho + KPI + Xóa mềm nháp | `Medium` | **Có** (3 bảng) | Đã có Q&A chốt → test chạy thẳng qua Gate 1 → Wave 1–3 |
| **2** | `SCR-GRN-002` (`SCR-GRN-002-create-edit/`) | Tạo mới & Chỉnh sửa Phiếu nhập kho (form động) | `High` | **Không** | Cố tình để `.sample.md` → **test Gate 1 Stop-and-Ask & `/resume`** + test **Wave 1 tự bỏ qua SQL** |
| **3** | `SCR-GRN-003` (`SCR-GRN-003-detail-confirm/`) | Chi tiết, Xác nhận cộng tồn kho & Hủy phiếu | `High` | **Có** (2 bảng) | Test transaction nguyên tử, `SELECT FOR UPDATE`, cấm tự xác nhận `403`, `@Version` `409` |

---

## 2. Cách 1 — Chạy Từng Bước Trong IDE (Mode A: `prompt-pack` — Khuyên dùng để kiểm tra kỹ)

Mở PowerShell tại thư mục `Coding_Agent`:

```powershell
Set-Location "C:\Users\User\Downloads\GEO\GEO\Coding_Agent"
```

### Màn hình 1: `SCR-GRN-001` (Danh sách Phiếu nhập kho)
```powershell
# Bước 1: Gate 1 — Phân tích đặc tả & kiểm tra câu hỏi mở
python -B -m lamt1_agent_coding.cli --mode prompt-pack qa --task SCR-GRN-001

# Bước 2: Gate 2 — Sinh kế hoạch chia chunk <= 300 LOC & duyệt (xem .ai/workspace/SCR-GRN-001/prompts/)
python -B -m lamt1_agent_coding.cli --mode prompt-pack plan --task SCR-GRN-001 --approve

# Bước 3: Wave 1 — Chuẩn bị prompt SQL Migration + TỰ ĐỘNG sinh TypeScript Client 0-token từ OpenAPI
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-db --task SCR-GRN-001

# Bước 4: Wave 1 (QA) — Sinh nháp kịch bản B1 (gắn [REQ-ID]) & Fixture/Seed/MSW Mock (duyệt B1 trước khi sang fixture)
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-scenario --task SCR-GRN-001 --mode draft --approve
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-fixture --task SCR-GRN-001 --scope all

# Bước 5: Wave 2 — Code BE/FE + Gen UT song song (đưa file *.prompt.md vào AI trong IDE để code thật)
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-be --task SCR-GRN-001   # BE Java + Gen UT Mockito (*ServiceTest.java) theo TDD
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-fe --task SCR-GRN-001   # FE React/TS + Gen UT Component (*.test.tsx)

# Bước 6: Wave 3 — Review độc lập, Gen IT/Screen Test, Kiểm tra Traceability & Chạy Test thật (UT + IT)
python -B -m lamt1_agent_coding.cli --mode prompt-pack review --task SCR-GRN-001
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-test --task SCR-GRN-001 --scope all   # Gen IT (Testcontainers *ControllerIT.java) + FE Screen Test + B1 Gap-Fill
python -B -m lamt1_agent_coding.cli --repo-root <duong-dan-repo-that> verify-trace --task SCR-GRN-001 --source-root <duong-dan-repo-that> --test-root <duong-dan-repo-that>
python -B -m lamt1_agent_coding.cli --repo-root <duong-dan-repo-that> verify --task SCR-GRN-001 --mode inner    # Chạy Compile + Lint + UT BE/FE (mvnw test, npm run test)
python -B -m lamt1_agent_coding.cli --repo-root <duong-dan-repo-that> verify --task SCR-GRN-001 --mode pre-mr   # Chạy Full UT + IT (mvnw verify -Dtest=*IT) + FE Test + SQL/Static/Permission/Trace Guard
```

### Màn hình 2: `SCR-GRN-002` (Test tính năng Gate 1 Stop-and-Ask & `/resume`)
```powershell
# 1. Chạy /qa khi CHƯA có 03-gate1-qa-resolved.md -> hệ thống dừng ở PAUSED_FOR_CONFIRMATION
python -B -m lamt1_agent_coding.cli --mode prompt-pack qa --task SCR-GRN-002 --simulate-open-questions

# 2. Giả lập BA đã chốt xong: đổi tên bản mẫu thành file chính thức rồi /resume
Copy-Item "..\Requirement\tasks\SCR-GRN-002-create-edit\03-gate1-qa-resolved.sample.md" `
          "..\Requirement\tasks\SCR-GRN-002-create-edit\03-gate1-qa-resolved.md"
python -B -m lamt1_agent_coding.cli --mode prompt-pack resume --task SCR-GRN-002 --approve

# 3. Tiếp tục Plan & Wave 1 (chú ý gen-db tự bỏ qua SQL vì không có 07-db-changes.md, chỉ sinh TS Client!)
python -B -m lamt1_agent_coding.cli --mode prompt-pack plan --task SCR-GRN-002 --approve
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-db --task SCR-GRN-002

# 4. Wave 1 (QA) — Sinh kịch bản B1 & Fixture/MSW Mock
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-scenario --task SCR-GRN-002 --mode draft --approve
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-fixture --task SCR-GRN-002 --scope all

# 5. Wave 2 — Code BE/FE + Gen UT song song
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-be --task SCR-GRN-002   # BE Java + Gen UT Mockito (*ServiceTest.java) theo TDD
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-fe --task SCR-GRN-002   # FE React/TS + Gen UT Component (*.test.tsx)

# 6. Wave 3 — Review độc lập, Gen IT/Screen Test, Kiểm tra Traceability & Chạy Test thật (UT + IT)
python -B -m lamt1_agent_coding.cli --mode prompt-pack review --task SCR-GRN-002
python -B -m lamt1_agent_coding.cli --mode prompt-pack gen-test --task SCR-GRN-002 --scope all   # Gen IT (Testcontainers *ControllerIT.java) + FE Screen Test + B1 Gap-Fill
python -B -m lamt1_agent_coding.cli --repo-root <duong-dan-repo-that> verify-trace --task SCR-GRN-002 --source-root <duong-dan-repo-that> --test-root <duong-dan-repo-that>
python -B -m lamt1_agent_coding.cli --repo-root <duong-dan-repo-that> verify --task SCR-GRN-002 --mode inner    # Chạy Compile + Lint + UT BE/FE (mvnw test, npm run test)
python -B -m lamt1_agent_coding.cli --repo-root <duong-dan-repo-that> verify --task SCR-GRN-002 --mode pre-mr   # Chạy Full UT + IT (mvnw verify -Dtest=*IT) + FE Test + Static/Permission/Trace Guard
```

### Màn hình 3: `SCR-GRN-003` (Chi tiết, Xác nhận cộng tồn kho & Hủy)
```powershell
# Chạy gộp Dev: qa -> plan -> gen-db -> gen-be (BE+UT) & gen-fe (FE+UT) -> verify inner (tự patch nếu fail) -> review
python -B -m lamt1_agent_coding.cli --mode prompt-pack --repo-root <duong-dan-repo-that> dev-full --task SCR-GRN-003 --approve

# Chạy gộp QA: gen-scenario -> gen-fixture -> gen-test (IT + FE Screen Test) -> verify-trace -> verify pre-mr (full UT+IT+Guards) -> output-report.md
python -B -m lamt1_agent_coding.cli --mode prompt-pack --repo-root <duong-dan-repo-that> qa-full --task SCR-GRN-003 --approve

# (Tùy chọn 1 lệnh duy nhất gộp cả dev-full + qa-full)
# python -B -m lamt1_agent_coding.cli --mode prompt-pack --repo-root <duong-dan-repo-that> run-task --task SCR-GRN-003 --approve
```

---

## 3. Cách 2 — Chạy Tự Động Bằng LLM API (Mode B: `api`)

Nếu muốn Agent gọi thẳng LLM API thay vì xuất `.prompt.md` cho IDE:

```powershell
$env:LAMT1_LLM_API_URL = "https://<openai-compatible-endpoint>/v1/chat/completions"
$env:LAMT1_LLM_API_KEY = "<your-api-key>"

python -B -m lamt1_agent_coding.cli --mode api --repo-root <duong-dan-repo-that> run-task --task SCR-GRN-001 --approve
```

*(Hoặc chạy thử offline hoàn toàn không tốn token với `--mode mock` để kiểm tra luồng điều phối trước).*

---

## 4. Cách Kiểm Chứng POC Đã Chạy Thành Công

Mở thư mục `.ai/workspace/<SCR-ID>/` và kiểm tra:
- [ ] `manifest.json`: khóa đúng `risk_level`, `requirement_ids`, `has_db_changes`, `design_sha256`.
- [ ] `generated/api-types.ts` & `generated/api-client.ts`: sinh ra **0-token** từ `05-api-spec-openapi.yaml`, đủ 100% import enum/DTO.
- [ ] `context-packets/`: `backend-generator*.md` **không chứa** tài liệu FE/UI; `frontend-generator*.md` **không chứa** tài liệu DB/Java Common.
- [ ] `prompts/*.prompt.md`: đã ghép đủ **11 `SKILL.md` `v2.0.0`** (System) + **JIT Context Packet** (User) — sẵn sàng dán/nạp vào bất kỳ AI IDE nào.
- [ ] Sau khi test xong, bạn có thể xóa `.ai/workspace/SCR-GRN-*` bất cứ lúc nào để giữ `Coding_Agent/` sạch.
