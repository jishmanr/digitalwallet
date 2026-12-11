import { Droplets, UtensilsCrossed } from "lucide-react";

export default function CategoryChip({ code, name }) {
  const Icon = code === "WATER" ? Droplets : UtensilsCrossed;
  return (
    <span className={`chip ${code.toLowerCase()}`}>
      <Icon size={13} />
      {name}
    </span>
  );
}
