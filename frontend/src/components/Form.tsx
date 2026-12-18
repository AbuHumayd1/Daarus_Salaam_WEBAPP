import {useId, type ReactNode} from 'react';
import {ApiError} from '../lib/api';

export function ErrorNote({error}: {error: unknown}) {
  if (!error) return null;
  const message = error instanceof ApiError ? error.message : 'Something went wrong. Please try again.';
  return <p className="form-error" role="alert">{message}</p>;
}

type FieldProps = {label: string; error?: string[]; hint?: string; children: (props: {id: string; 'aria-describedby'?: string; 'aria-invalid'?: boolean}) => ReactNode};
export function Field({label, error, hint, children}: FieldProps) {
  const id = useId();
  const describedBy = [hint ? `${id}-hint` : '', error?.length ? `${id}-err` : ''].filter(Boolean).join(' ') || undefined;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children({id, 'aria-describedby': describedBy, 'aria-invalid': error?.length ? true : undefined})}
      {hint && <small id={`${id}-hint`}>{hint}</small>}
      {error?.length ? <small id={`${id}-err`} className="field-error">{error[0]}</small> : null}
    </div>
  );
}
