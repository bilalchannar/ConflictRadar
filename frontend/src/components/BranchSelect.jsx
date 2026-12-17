import { useCallback, useRef, useState } from "react";
import { AnchoredMenu } from "./AnchoredMenu.jsx";
import { Icon } from "./Icon.jsx";

export function BranchSelect({ label, value, branches, disabledValue, placeholder, onChange }) {
  const [open, setOpen] = useState(false);
  const triggerRef = useRef(null);
  const selectedBranch = branches.find((branch) => branch.name === value);
  const listboxId = `${label.toLowerCase().replaceAll(" ", "-")}-branch-options`;

  const closeMenu = useCallback(() => setOpen(false), []);

  return (
    <div className="form-field">
      <span className="field-label" id={`${listboxId}-label`}>{label}</span>
      <div className="branch-picker-wrap">
        <button
          aria-controls={listboxId}
          aria-expanded={open}
          aria-haspopup="listbox"
          aria-labelledby={`${listboxId}-label`}
          className="branch-trigger"
          onClick={() => setOpen((current) => !current)}
          onKeyDown={(event) => {
            if (event.key === "ArrowDown") {
              event.preventDefault();
              setOpen(true);
            }
          }}
          ref={triggerRef}
          type="button"
        >
          <span className="repo-picker-icon"><Icon name="branches" size={17} /></span>
          <span className="branch-trigger-copy">
            <strong>{selectedBranch?.name || placeholder}</strong>
            {selectedBranch ? <small>{selectedBranch.commit_sha.slice(0, 8)}</small> : null}
          </span>
          <Icon className={`theme-chevron ${open ? "is-open" : ""}`} name="chevron" size={14} />
        </button>
        <AnchoredMenu
          anchorRef={triggerRef}
          className="branch-menu theme-menu"
          id={listboxId}
          label={`${label} branches`}
          maxHeight={300}
          onClose={closeMenu}
          open={open}
        >
          {branches.map((branch) => {
            const disabled = branch.name === disabledValue;
            return (
              <button
                aria-selected={value === branch.name}
                className={`repository-option branch-option${value === branch.name ? " is-selected" : ""}`}
                disabled={disabled}
                key={branch.name}
                onClick={() => {
                  onChange(branch.name);
                  setOpen(false);
                }}
                role="option"
                type="button"
              >
                <span title={branch.commit_sha}>
                  <strong>{branch.name}</strong>
                  <small>{branch.commit_sha}</small>
                </span>
                {value === branch.name ? <Icon name="check" size={16} /> : null}
              </button>
            );
          })}
        </AnchoredMenu>
      </div>
    </div>
  );
}
