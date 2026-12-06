# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Phase 4: Complete production readiness
  - Packaging with pyproject.toml
  - Rich CLI with 6 subcommands
  - Observability (LangSmith tracing, metrics, dashboard)
  - Self-modification tools
  - CI/CD pipeline with GitHub Actions
  - Contributing guidelines & code of conduct

### Changed
- Improved CLI with subcommands

## [2.0.0] - 2026-12-06

### Added
- Phase 3: Debate Pattern Implementation
  - DebateEngine with configurable agents (proponent, opponent, judge)
  - Multi-round debates with rebuttals
  - Structured JSON output from judge
  - Final synthesis report generation
  - LangChain integration (DebateRunnable, @tool, BaseTool)
- Phase 2: LangFlow Visual Integration
  - 9 custom components (Agent, 7 Tools, ProjectManager, QuickProject)
  - 6 pre-built flow templates (chat, project, code, research, data, debate)
  - LangFlowBridge for Darwin ↔ LangFlow execution
  - Template loader system
- Phase 1: LangChain Native Integration
  - DarwinChatModel (BaseChatModel compatible)
  - 7 @tool functions + 8 BaseTool classes
  - Budget/cost/LangSmith callbacks
  - HandoffMemory + ConversationMemory
  - SubgraphRunnable + 3 pre-built pipelines (research, code, data)
  - DarwinModelFactory for tier-based model selection

### Changed
- Updated complexity router to recognize debate as premium tier
- Added debate capability to 5 premium agents
- Fixed circular imports with lazy loading

## [1.0.0] - 2026-12-01

### Added
- Core Darwin orchestration
  - Multi-agent orchestration with tier-based routing
  - Token budget management with hard limits
  - Parallel execution with dependency resolution
  - Artifact validation (code, text, data, search)
  - Anti-hallucination measures
  - Context handoff between subtasks
- Built-in tools
  - Python executor (sandboxed)
  - Web search (DuckDuckGo)
  - File I/O (read, write, list, archive)
- Configuration via agents.yaml
- CLI interface

---

## Release Notes Format

Each release follows this structure:

```
## [VERSION] - YYYY-MM-DD

### Added
- New features

### Changed
- Changes in existing functionality

### Deprecated
- Soon-to-be removed features

### Removed
- Removed features

### Fixed
- Bug fixes

### Security
- Vulnerability fixes
```