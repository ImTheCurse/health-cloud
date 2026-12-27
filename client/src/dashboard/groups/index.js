import AirIcon from "@mui/icons-material/Air";
import BedtimeIcon from "@mui/icons-material/Bedtime";
import DirectionsWalkIcon from "@mui/icons-material/DirectionsWalk";
import FavoriteIcon from "@mui/icons-material/Favorite";
import FitnessCenterIcon from "@mui/icons-material/FitnessCenter";
import HomeIcon from "@mui/icons-material/Home";
import RestaurantIcon from "@mui/icons-material/Restaurant";

import Activity from "./Activity.jsx";
import Breathing from "./Breathing.jsx";
import Exercise from "./Exercise.jsx";
import FoodBody from "./FoodBody.jsx";
import Heart from "./Heart.jsx";
import Sleep from "./Sleep.jsx";

const EXERCISE_SECTIONS = [
  { id: "sessions", label: "Sessions" },
  { id: "recovery", label: "Recovery" },
  { id: "drift", label: "Drift" },
];

/** The page without a tab, for the side menu. */
export const HOME = { label: "Home", Icon: HomeIcon };

/**
 * The dashboard's tabs. `bucketed` marks a tab with a route that takes a bucket
 * size, which is the only kind the hourly / daily switch changes. `sections` are
 * its sub-tabs, for a tab that has them; the first is the default. `Icon` is for
 * the side menu.
 */
export const GROUPS = [
  { id: "heart", label: "Heart", Icon: FavoriteIcon, Component: Heart, bucketed: true },
  { id: "sleep", label: "Sleep", Icon: BedtimeIcon, Component: Sleep, bucketed: false },
  { id: "breathing", label: "Breathing & oxygen", Icon: AirIcon, Component: Breathing, bucketed: true },
  { id: "activity", label: "Activity", Icon: DirectionsWalkIcon, Component: Activity, bucketed: true },
  { id: "exercise", label: "Exercise", Icon: FitnessCenterIcon, Component: Exercise, bucketed: false, sections: EXERCISE_SECTIONS },
  { id: "food", label: "Food & body", Icon: RestaurantIcon, Component: FoodBody, bucketed: false },
];

export const GROUP_IDS = GROUPS.map((group) => group.id);
export const SECTION_IDS = GROUPS.flatMap((group) => group.sections ?? []).map((section) => section.id);
