export default function Field({ label, name, error, ...props }) {
  return (
    <label className="field">
      <span>{label}</span>
      <input name={name} {...props} />
      {error && <small className="err">{error}</small>}
    </label>
  );
}
