"""LamT1_Agent_Coding Internal Engines Package (100% Self-Contained, Offline-Ready, Zero External Binaries).

Provides 9 internal engineering engines tuned for Enterprise Java Spring Boot + React TypeScript + PostgreSQL:
- LamT1CodeMapEngine (+ LamT1RelativeIndenter): Native AST symbol map, Java interface dispatch, Louvain arch, surgical symbol editor.
- LamT1StaticScanner: Declarative AST + relational rule scanner for GEO-ERP A1-A3 anti-patterns.
- LamT1ContractEngine: 0-token OpenAPI 3.x -> TypeScript DTO/client generator & Direction x Effect breaking diff.
- LamT1SqlGuardEngine: 27-rule PostgreSQL zero-downtime + Flyway transaction-state + GEO-ERP A4 migration guard.
- LamT1ProtocolEngine: LamT1 Iron Laws, Floor Guard, Adversarial Review & 4-phase patch protocols.
- LamT1LogCompactor: Command-aware Maven/Gradle/tsc/Vitest/psql log compactor + Tee/Recall store.
- LamT1FloorGuard: Diff-scoped suppression, test-weakening, flaky-sleep & threshold-ratchet blocker.
- LamT1SpecEngine (+ LamT1ArtifactGraph): Deterministic brownfield Delta-Spec validator/merger & topological DAG.
- LamT1SecretGuard: Shannon-entropy + multi-pass decoded enterprise secret & PII scrubber.
"""

from lamt1_agent_coding.engines.code_map import LamT1CodeMapEngine, LamT1RelativeIndenter, LamT1SchemaGraph
from lamt1_agent_coding.engines.contract_engine import LamT1ContractEngine
from lamt1_agent_coding.engines.floor_guard import LamT1FloorGuard
from lamt1_agent_coding.engines.log_compactor import LamT1LogCompactor
from lamt1_agent_coding.engines.protocol_engine import LamT1ProtocolEngine
from lamt1_agent_coding.engines.secret_guard import LamT1SecretGuard
from lamt1_agent_coding.engines.spec_engine import LamT1ArtifactGraph, LamT1SpecEngine
from lamt1_agent_coding.engines.sql_guard import LamT1SqlGuardEngine
from lamt1_agent_coding.engines.static_scanner import LamT1StaticScanner

__all__ = [
    "LamT1CodeMapEngine",
    "LamT1RelativeIndenter",
    "LamT1SchemaGraph",
    "LamT1StaticScanner",
    "LamT1ContractEngine",
    "LamT1SqlGuardEngine",
    "LamT1ProtocolEngine",
    "LamT1LogCompactor",
    "LamT1FloorGuard",
    "LamT1SpecEngine",
    "LamT1ArtifactGraph",
    "LamT1SecretGuard",
]
