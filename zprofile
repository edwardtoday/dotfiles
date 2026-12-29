# The following lines were added by Docker Desktop to add commands to your PATH.
export PATH="$PATH:$HOME/.docker/bin"
# End of Docker Desktop section.

# for mactex
eval $(/usr/libexec/path_helper -s)

##############################################################################
# Import the shell-agnostic (Bash or Zsh) environment config
##############################################################################
source ~/.profile

[ -r ~/.extra_login ] && [ -f ~/.extra_login ] && source ~/.extra_login

if [[ -o interactive ]]; then
  ##############################################################################
  # Interactive shell behavior
  ##############################################################################

  HISTFILE=~/.zsh_history # Where to save history to disk
  setopt APPEND_HISTORY   # adds history
  setopt AUTO_CONTINUE    # Background processes aren't killed on exit of shell
  setopt COMPLETE_IN_WORD
  setopt CORRECT
  setopt EXTENDED_HISTORY # add timestamps to history
  setopt HIST_IGNORE_ALL_DUPS # don't record dupes in history
  setopt HIST_REDUCE_BLANKS
  setopt HIST_VERIFY
  setopt IGNORE_EOF
  setopt INC_APPEND_HISTORY SHARE_HISTORY # adds history incrementally and share it across sessions
  setopt LOCAL_OPTIONS                    # allow functions to have local options
  setopt LOCAL_TRAPS                      # allow functions to have local traps
  setopt NO_BG_NICE                       # don't nice background tasks
  setopt NO_HUP
  setopt NO_LIST_BEEP
  setopt PROMPT_SUBST
  setopt RM_STAR_WAIT # prompts for confirmation after 'rm *' etc

  # don't expand aliases _before_ completion has finished
  #   like: git comm-[tab]
  setopt complete_aliases

  typeset -f newtab >/dev/null 2>&1 && zle -N newtab
  [ -r /opt/homebrew/opt/autoenv/activate.sh ] && source /opt/homebrew/opt/autoenv/activate.sh
fi

# 仅在 Homebrew Ruby 可用时设置其路径和 gem 环境。
if [[ -x /opt/homebrew/opt/ruby/bin/ruby ]]; then
  export PATH="/opt/homebrew/opt/ruby/bin:$PATH"
  export GEM_HOME="${GEM_HOME:-/opt/homebrew/lib/ruby/gems/$(/opt/homebrew/opt/ruby/bin/ruby -e 'print RbConfig::CONFIG["ruby_version"]')}"
  # 防止历史环境里残留的尾随空格污染 PATH（如 "...gems/4.x.x /bin"）
  GEM_HOME="${GEM_HOME%"${GEM_HOME##*[![:space:]]}"}"
  export PATH="$GEM_HOME/bin:$PATH"
fi
export PATH="$HOME/.cargo/bin:$PATH"

# PATH de-dup and prune for login shells
if [ -n "$PATH" ]; then
  typeset -Ua _p
  typeset -a deduped
  typeset seen=""
  _p=(${(s/:/)PATH})
  for d in "${_p[@]}"; do
    [[ -d "$d" ]] || continue
    case ":$seen:" in *:"$d":*) continue;; esac
    seen="$seen:$d"
    deduped+="$d"
  done
  export PATH="${(j/:/)deduped}"
  unset _p deduped seen
fi
