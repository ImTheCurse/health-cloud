import ExpandLess from "@mui/icons-material/ExpandLess";
import ExpandMore from "@mui/icons-material/ExpandMore";
import MenuIcon from "@mui/icons-material/Menu";
import Collapse from "@mui/material/Collapse";
import Drawer from "@mui/material/Drawer";
import IconButton from "@mui/material/IconButton";
import List from "@mui/material/List";
import ListItemButton from "@mui/material/ListItemButton";
import ListItemIcon from "@mui/material/ListItemIcon";
import ListItemText from "@mui/material/ListItemText";
import { useState } from "react";

import { GROUPS, HOME } from "./dashboard/groups/index.js";

/**
 * A button that slides out a list of every page. A page with sub-tabs opens a
 * sub-menu of them, closed each time the menu is opened.
 *
 * `onOpen(group, section)` goes there; both null is the home page.
 */
export default function SideMenu({ state, onOpen }) {
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(null);
  const show = () => {
    setExpanded(null);
    setOpen(true);
  };
  const go = (group, section = null) => {
    setOpen(false);
    onOpen(group, section);
  };

  return (
    <>
      <IconButton aria-label="Pages" aria-expanded={open} onClick={show}>
        <MenuIcon fontSize="small" />
      </IconButton>
      <Drawer open={open} onClose={() => setOpen(false)} slotProps={{ paper: { className: "side-menu" } }}>
        <span className="wordmark">health·cloud</span>
        <List component="nav" aria-label="Pages">
          <Item page={HOME} selected={!state.group} onClick={() => go(null)} />
          {GROUPS.map((group) => {
            const current = state.group === group.id;
            if (!group.sections) {
              return <Item key={group.id} page={group} selected={current} onClick={() => go(group.id)} />;
            }
            const [first] = group.sections;
            const isExpanded = expanded === group.id;
            return (
              <div key={group.id}>
                <Item
                  page={group}
                  selected={current && !isExpanded}
                  expanded={isExpanded}
                  onClick={() => setExpanded(isExpanded ? null : group.id)}
                />
                <Collapse in={isExpanded} unmountOnExit>
                  {group.sections.map((section) => (
                    <Item
                      key={section.id}
                      page={section}
                      nested
                      selected={current && (state.section ?? first.id) === section.id}
                      // The first section is the default, which the URL leaves out.
                      onClick={() => go(group.id, section === first ? null : section.id)}
                    />
                  ))}
                </Collapse>
              </div>
            );
          })}
        </List>
      </Drawer>
    </>
  );
}

/** `expanded` is set only on an item that opens a sub-menu. */
function Item({ page, nested = false, selected, expanded, onClick }) {
  const { Icon, label } = page;
  return (
    <ListItemButton
      selected={selected}
      aria-current={selected ? "page" : undefined}
      aria-expanded={expanded}
      onClick={onClick}
      sx={nested ? { pl: 7, py: 0.25 } : undefined}
    >
      {Icon && (
        <ListItemIcon>
          <Icon fontSize="small" />
        </ListItemIcon>
      )}
      <ListItemText primary={label} />
      {expanded !== undefined && (expanded ? <ExpandLess fontSize="small" /> : <ExpandMore fontSize="small" />)}
    </ListItemButton>
  );
}
