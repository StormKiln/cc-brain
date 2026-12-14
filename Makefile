PYTHON ?= python3
BRAIN  := $(PYTHON) scripts/brain.py

.PHONY: help list doctor check render docs tracker install update uninstall status test smoke quality set-default-agent unset-default-agent

help: ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-20s %s\n", $$1, $$2}'

list: ## Show each persona's model, effort, access and runtime
	@$(BRAIN) list

doctor: ## Check the prerequisites (python, git, make, claude, herdr, gh/acli, PATH)
	@$(BRAIN) doctor

check: ## Validate personas, pipelines and permission rules (fails if docs/pipelines.md is stale); show drift from this checkout
	@$(BRAIN) check

render: ## Build Claude agents and herdr templates into build/
	@$(BRAIN) render

docs: ## Regenerate docs/pipelines.md from pipelines/*.md
	@$(BRAIN) docs

# Pass a tracker setting only when it was given on the make command line, so an
# exported PROJECT or DIR in the shell is ignored, and single-quote it safely.
tracker_arg = $(if $(filter command line,$(origin $(1))),--$(2) '$(subst ','\'',$(value $(1)))')

tracker: ## Show or set the default tracker: make tracker [KIND=github|jira|markdown PROJECT=ABC SITE=host DIR=docs/issues]
	@$(PYTHON) scripts/tracker.py $(call tracker_arg,KIND,kind) $(call tracker_arg,PROJECT,project) $(call tracker_arg,SITE,site) $(call tracker_arg,DIR,dir)

install: ## Render, symlink into ~/.claude/agents and ~/.config/herdr-core/templates, add the pull hooks
	@$(BRAIN) install

update: ## Pull the latest changes and reinstall
	@BRAIN_SKIP_HOOK=1 git pull --ff-only
	@$(BRAIN) install

uninstall: ## Remove everything install wrote (links, launcher, hooks, build/, tracker setting, default agent); keeps work packets
	@$(BRAIN) uninstall

status: ## Show which personas are installed
	@$(BRAIN) status

test: ## Run the script's tests
	@$(PYTHON) -m unittest discover -s tests -v

smoke: ## Load every installed persona for real with `claude -p` (small, real requests; run `make install` first)
	@$(BRAIN) smoke

quality: check render test ## Everything CI runs

set-default-agent: ## Make every new `claude` session start as the Orchestrator (edits ~/.claude/settings.json)
	@$(PYTHON) scripts/set_default_agent.py orchestrator

unset-default-agent: ## Undo set-default-agent (edits ~/.claude/settings.json)
	@$(PYTHON) scripts/set_default_agent.py --unset
