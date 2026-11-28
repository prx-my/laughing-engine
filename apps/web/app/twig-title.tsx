export default function TwigTitle({ text, id, className, label }: {
  text: string;
  id: string;
  className: string;
  label?: string;
}) {
  return (
    <h1 id={id} className={className} aria-label={label}>
      <span className="twig-title-sweep">
        <span className="twig-gold twig-title-ink">{text}</span>
        <span className="twig-title-halo" aria-hidden="true">{text}</span>
      </span>
    </h1>
  );
}
