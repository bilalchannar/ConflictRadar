import { memo, useEffect, useState } from "react";
import { Icon } from "./Icon.jsx";
import { EmptyState, StatusMessage } from "./StatusMessage.jsx";

export const BranchPanel = memo(function BranchPanel({
  repository,
  branches,
  loading,
  error,
  onRetry,
}) {
  const [showAllBranches, setShowAllBranches] = useState(false);
  const visibleBranches = showAllBranches ? branches : branches.slice(0, 5);

  useEffect(() => {
    setShowAllBranches(false);
  }, [repository?.repository_id]);

  return (
    <section aria-labelledby="branches-title" className="panel section-anchor" id="branches">
      <div className="panel-heading">
        <div>
          <h2 id="branches-title">Configured repository</h2>
          <p>Upstream repository and branch references returned by the local API.</p>
        </div>
        {branches.length > 0 ? (
          <span className="branch-count">
            {branches.length > 5 && !showAllBranches
              ? `5 of ${branches.length} branches`
              : `${branches.length} branches`}
          </span>
        ) : null}
      </div>

      {repository ? (
        <div className="repository-meta">
          <span aria-hidden="true" className="repo-avatar">
            <Icon name="repository" size={19} />
          </span>
          <div className="repo-meta-copy">
            <p className="repo-name">{repository.full_name}</p>
            <p className="repo-path">{repository.description}</p>
          </div>
          <a
            aria-label={`Open ${repository.full_name} on GitHub`}
            className="repository-open-link"
            href={repository.github_url}
            rel="noreferrer"
            target="_blank"
          >
            <Icon name="externalLink" size={16} />
          </a>
        </div>
      ) : null}

      {error ? (
        <StatusMessage
          actionLabel="Retry branch loading"
          kind="error"
          message={`${error} Check the configured repository and backend, then retry.`}
          onAction={onRetry}
          title="Could not load branches"
        />
      ) : loading ? (
        <StatusMessage kind="loading" message="Loading real Git branch references…" />
      ) : branches.length === 0 ? (
        <EmptyState
          message="The configured GitHub mirror has no branch references. Update it with the repository setup script."
          title="No branches available"
        />
      ) : (
        <>
          <div className="branch-table-wrap">
          <table className="branch-table" id="branch-reference-table">
            <thead>
              <tr>
                <th scope="col">Branch</th>
                <th scope="col">Full commit SHA</th>
              </tr>
            </thead>
            <tbody>
              {visibleBranches.map((branch) => (
                <tr key={branch.name}>
                  <td className="branch-name">
                    <a href={branch.branch_url} rel="noreferrer" target="_blank">
                      {branch.name}
                    </a>
                  </td>
                  <td>
                    <a
                      aria-label={`Open commit ${branch.commit_sha} on GitHub`}
                      href={branch.commit_url}
                      rel="noreferrer"
                      target="_blank"
                    >
                      <code className="commit-sha">{branch.commit_sha}</code>
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
          {branches.length > 5 ? (
            <div className="branch-list-actions">
              <span className="branch-list-note">
                {showAllBranches ? `Showing all ${branches.length} branches` : `Showing 5 of ${branches.length} branches`}
              </span>
              <button
                aria-controls="branch-reference-table"
                aria-expanded={showAllBranches}
                className="text-button branch-toggle"
                onClick={() => setShowAllBranches((current) => !current)}
                type="button"
              >
                {showAllBranches ? "Show less" : `Show all ${branches.length}`}
                <Icon className={showAllBranches ? "branch-toggle-icon is-open" : "branch-toggle-icon"} name="chevron" size={14} />
              </button>
            </div>
          ) : null}
        </>
      )}
    </section>
  );
});
