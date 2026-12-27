import { createContext, useContext } from "react";

/**
 * The signed-in user's birth year and sex, and a way to ask for them.
 *
 * `profile` is undefined until it is known, null while not given yet, and
 * `{ birth_year, sex }` after that.
 */
export const ProfileContext = createContext({ profile: undefined, ask: () => {} });

export function useProfile() {
  return useContext(ProfileContext);
}
