# C.2 — Definition of Done Kỹ thuật (DoD)

> **Owner:** Tech Lead | **Version:** 1.0.0

Một phần code hoặc task chỉ được coi là **HOÀN THÀNH** khi đạt đủ **100%** các tiêu chí sau:

1. **Build Pass:** Backend (`./mvnw test-compile`) và Frontend (`npm run build` / `tsc --noEmit`) biên dịch thành công, 0 lỗi.
2. **Test Pass:** 100% Unit Test BE, Integration Test (Testcontainers PostgreSQL) và FE Test (Vitest) đều PASS; Coverage trên code mới ≥ `80%`.
3. **Static Analysis Pass:** Checkstyle, ESLint, Prettier, SonarQube, ArchUnit, `ast-grep` và SQLFluff đạt **`0 Blocker` / `0 Critical`**.
4. **Kích thước thay đổi:** Độ dài mỗi phần code thay đổi khoảng **`~300` dòng** (tối đa `350` dòng không tính import & file auto-generated).
5. **Traceability & Compliance:** Tuân thủ tuyệt đối Ma trận quyền (`03-permission-matrix.md`) và đạt `100%` truy vết `Requirement ID → Code → Test`.
