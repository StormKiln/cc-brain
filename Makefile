PYTHON ?= python3
BRAIN  := $(PYTHON) scripts/brain.py

.PHONY: help check render install update uninstall status test set-default-agent unset-default-agent

help: ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-18s %s\n", $$1, $$2}'

check: ## Validate persona frontmatter, names and permission rules
	@$(BRAIN) check

render: ## Build Claude agents and herdr templates into build/
	@$(BRAIN) render

install: ## Render, symlink into ~/.claude/agents and ~/.config/herdr-core/templates, add the pull hooks
	@$(BRAIN) install

update: ## Pull the latest changes and reinstall
	@BRAIN_SKIP_HOOK=1 git pull --ff-only
	@$(BRAIN) install

uninstall: ## Remove only the links and git hooks this repo installed
	@$(BRAIN) uninstall

status: ## Show which personas are installed
	@$(BRAIN) status

test: ## Run the script's tests
	@$(PYTHON) -m unittest discover -s tests -v

set-default-agent: ## Make every new `claude` session start as the Orchestrator (edits ~/.claude/settings.json)
	@$(PYTHON) scripts/set_default_agent.py orchestrator

unset-default-agent: ## Undo set-default-agent (edits ~/.claude/settings.json)
	@$(PYTHON) scripts/set_default_agent.py --unset
