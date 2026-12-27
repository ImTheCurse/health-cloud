import Button from "@mui/material/Button";

import RatingBar from "./charts/RatingBar.jsx";
import { NORMS, personOn } from "./norms.js";
import { useProfile } from "./profileContext.js";

const list = new Intl.ListFormat("en", { type: "conjunction" });

/**
 * A day's figures on their normal ranges, one scale each.
 *
 * - `values`: `{ [key of NORMS]: number | null }`, in the order to show; a null is left out.
 * - `day`: the ISO date they are from, which decides the age to compare with.
 *
 * Figures whose range depends on age and sex ask for the profile until it is given.
 */
export default function NormBars({ values, day }) {
  const { profile, ask } = useProfile();
  const present = Object.entries(values).filter(([, value]) => value !== null && value !== undefined);
  const waiting = present.filter(([key]) => NORMS[key].personal && !profile);

  return (
    <>
      {present.map(([key, value]) => {
        const { label, digits, personal, scaleOf } = NORMS[key];
        if (personal && !profile) return null;
        const scale = scaleOf(personal ? personOn(profile, day) : undefined);
        if (!scale) return null;
        const printed = digits === null ? value : Number(value.toFixed(digits));
        return <RatingBar key={key} label={label} value={printed} {...scale} />;
      })}
      {profile === null && waiting.length > 0 && (
        <p className="norm-ask">
          <Button variant="outlined" size="small" onClick={ask}>
            Add your details
          </Button>{" "}
          to compare {list.format(waiting.map(([key]) => NORMS[key].label.replace(/^[A-Z](?=[a-z])/, (c) => c.toLowerCase())))} with
          people your age.
        </p>
      )}
    </>
  );
}
