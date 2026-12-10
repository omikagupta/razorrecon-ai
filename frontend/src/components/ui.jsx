import { Link, NavLink } from "react-router-dom";

export function Button({ to, variant = "primary", type = "button", children, ...props }) {
  const className = "ml-button ml-button--" + variant;
  return to ? <Link className={className} to={to} {...props}>{children}</Link>
    : <button className={className} type={type} {...props}>{children}</button>;
}

export function Input({ label, hint, name, ...props }) {
  return <label className="ml-input">{label}<input name={name} aria-describedby={hint ? name + "-hint" : undefined} {...props} />
    {hint && <small id={name + "-hint"}>{hint}</small>}</label>;
}

export function Badge({ children, tone = "neutral" }) {
  return <span className={"ml-badge ml-badge--" + tone}>{children}</span>;
}

export function Card({ children, className = "" }) {
  return <section className={"ml-card " + className}>{children}</section>;
}

export function Table({ caption, headings, children }) {
  return <div className="ml-table-wrap" tabIndex={0} role="region" aria-label={caption}>
    <table className="ml-table"><caption className="sr-only">{caption}</caption>
      <thead><tr>{headings.map(heading => <th scope="col" key={heading}>{heading}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>;
}

export function Alert({ title, children }) {
  return <section className="ml-alert" role="alert"><strong>{title}</strong>{children}</section>;
}

export function EmptyState({ title, children }) {
  return <section className="ml-empty"><h1>{title}</h1>{children}</section>;
}

export function Navigation({ label, items, onNavigate, id }) {
  return <nav aria-label={label} id={id} className="ml-nav">
    {items.map(([name, to]) => <NavLink end={to === "/"} key={to} to={to} onClick={onNavigate}>{name}</NavLink>)}
  </nav>;
}

export function PageHeader({ label, title, description }) {
  return <header className="ml-page-header"><p className="ml-eyebrow">{label}</p><h1>{title}</h1><p>{description}</p></header>;
}

export function Loading({ label = "Loading workspace…" }) {
  return <div role="status" className="ml-loading">
    <span>{label}</span><i aria-hidden="true" /><i aria-hidden="true" /><i aria-hidden="true" />
  </div>;
}
