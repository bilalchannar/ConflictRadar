import { useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

export function AnchoredMenu({
  anchorRef,
  open,
  onClose,
  id,
  label,
  className,
  maxHeight = 320,
  children,
}) {
  const menuRef = useRef(null);
  const [position, setPosition] = useState(null);

  useLayoutEffect(() => {
    if (!open) {
      setPosition(null);
      return undefined;
    }

    const updatePosition = () => {
      const anchor = anchorRef.current;
      const menu = menuRef.current;
      if (!anchor || !menu) return;

      const rect = anchor.getBoundingClientRect();
      const viewportWidth = document.documentElement.clientWidth;
      const layoutViewportHeight = document.documentElement.clientHeight;
      const visualViewportHeight = window.visualViewport?.height;
      const viewportHeight = Number.isFinite(visualViewportHeight)
        ? Math.min(layoutViewportHeight, visualViewportHeight)
        : layoutViewportHeight;
      const edge = 8;
      const gap = 6;
      const width = Math.min(rect.width, viewportWidth - edge * 2);
      const maxMenuHeight = Math.min(maxHeight, viewportHeight - edge * 2);
      const availableBelow = viewportHeight - rect.bottom - gap - edge;
      const availableAbove = rect.top - gap - edge;
      const shouldOpenAbove =
        menu.scrollHeight > availableBelow && availableAbove > availableBelow;
      const availableHeight = shouldOpenAbove ? availableAbove : availableBelow;
      const fittedHeight = Math.min(maxMenuHeight, Math.max(80, availableHeight));
      const menuHeight = Math.min(menu.scrollHeight, fittedHeight);
      const preferredTop = shouldOpenAbove
        ? rect.top - gap - menuHeight
        : rect.bottom + gap;
      const maxTop = Math.max(edge, viewportHeight - menuHeight - edge);
      const top = Math.min(Math.max(edge, preferredTop), maxTop);
      const left = Math.min(
        Math.max(edge, rect.left),
        viewportWidth - width - edge,
      );
      const next = {
        position: "fixed",
        top,
        left,
        width,
        maxHeight: fittedHeight,
        overflowY: "auto",
        zIndex: 1000,
      };

      setPosition((current) =>
        current &&
        current.top === next.top &&
        current.left === next.left &&
        current.width === next.width &&
        current.maxHeight === next.maxHeight
          ? current
          : next,
      );
    };

    updatePosition();
    window.addEventListener("scroll", updatePosition, true);
    window.addEventListener("resize", updatePosition);
    window.visualViewport?.addEventListener("scroll", updatePosition);
    window.visualViewport?.addEventListener("resize", updatePosition);
    const resizeObserver =
      typeof ResizeObserver === "undefined"
        ? null
        : new ResizeObserver(updatePosition);
    if (anchorRef.current) resizeObserver?.observe(anchorRef.current);
    if (menuRef.current) resizeObserver?.observe(menuRef.current);

    const closeOutside = (event) => {
      if (
        !anchorRef.current?.contains(event.target) &&
        !menuRef.current?.contains(event.target)
      ) {
        onClose();
      }
    };
    const closeOnEscape = (event) => {
      if (event.key === "Escape") {
        onClose();
        anchorRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("keydown", closeOnEscape);

    return () => {
      window.removeEventListener("scroll", updatePosition, true);
      window.removeEventListener("resize", updatePosition);
      window.visualViewport?.removeEventListener("scroll", updatePosition);
      window.visualViewport?.removeEventListener("resize", updatePosition);
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("keydown", closeOnEscape);
      resizeObserver?.disconnect();
    };
  }, [anchorRef, maxHeight, onClose, open]);

  if (!open) return null;

  return createPortal(
    <div
      aria-label={label}
      className={className}
      data-anchored-menu=""
      id={id}
      ref={menuRef}
      role="listbox"
      style={position || { position: "fixed", top: -10000, left: -10000 }}
    >
      {children}
    </div>,
    document.body,
  );
}
