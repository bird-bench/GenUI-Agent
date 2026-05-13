import React from "react";
import FormControl from "@mui/material/FormControl";
import FormControlLabel from "@mui/material/FormControlLabel";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import Select from "@mui/material/Select";
import Slider from "@mui/material/Slider";
import Switch from "@mui/material/Switch";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import IconButton from "@mui/material/IconButton";
import SubMenuIconLeft from "@mui/icons-material/KeyboardArrowRight";
import SubMenuIconRight from "@mui/icons-material/KeyboardArrowLeft";

export interface EnumFeatureMenuItemProps<Value extends string> {
    label: React.ReactNode;
    options: [label: React.ReactNode, value: Value][];
    value: Value;
    setValue: (value: Value) => void;
    disabled?: boolean;
}

export function EnumFeatureMenuItem<Value extends string>({
    label,
    options,
    value,
    setValue,
    disabled,
}: EnumFeatureMenuItemProps<Value>) {
    return (
        <MenuItem>
            <FormControl variant="standard" sx={{ width: "100%" }} disabled={disabled}>
                <Typography variant="body2">{label}</Typography>
                <Select value={value} onChange={(event) => setValue(event.target.value as Value)} disabled={disabled}>
                    {options.map(([label, value]) => (
                        <MenuItem key={value} value={value}>
                            {label}
                        </MenuItem>
                    ))}
                </Select>
            </FormControl>
        </MenuItem>
    );
}

export interface BooleanFeatureMenuItemProps {
    label: React.ReactNode;
    value: boolean;
    setValue: (value: boolean) => void;
    disabled?: boolean;
}

export function BooleanFeatureMenuItem({ label, value, setValue, disabled }: BooleanFeatureMenuItemProps) {
    return (
        <MenuItem sx={{ width: "100%" }}>
            <FormControlLabel
                label={label}
                sx={{ width: "100%" }}
                disabled={disabled}
                control={
                    <Switch checked={value} onChange={(_event, checked) => setValue(checked)} disabled={disabled} />
                }
            />
        </MenuItem>
    );
}

export interface IntegerFeatureMenuItemProps {
    label: React.ReactNode;
    min: number;
    max: number;
    infinity?: number;
    value: number;
    setValue: (value: number) => void;
    disabled?: boolean;
}

export function IntegerFeatureMenuItem({
    label,
    min,
    max,
    infinity,
    value,
    setValue,
    disabled,
}: IntegerFeatureMenuItemProps) {
    const marks = React.useMemo(() => {
        return [...new Array(max - min + (infinity !== undefined ? 2 : 1))].map((_, i) => ({
            value: i + min,
            label: i + min > max ? "∞" : String(i + min),
        }));
    }, [min, max, infinity]);
    return (
        <MenuItem>
            <FormControl variant="standard" sx={{ width: "100%" }} disabled={disabled}>
                <Typography variant="body2">{label}</Typography>
                <Slider
                    value={value}
                    step={1}
                    marks={marks}
                    min={min}
                    max={infinity !== undefined ? max + 1 : max}
                    onChange={(_event, value) =>
                        typeof value === "number" && setValue(infinity !== undefined && value > max ? infinity : value)
                    }
                    disabled={disabled}
                />
            </FormControl>
        </MenuItem>
    );
}

export interface StringFeatureMenuItemProps {
    label: React.ReactNode;
    width?: string | number;
    placeholder?: string;
    password?: boolean;
    value: string;
    setValue: (value: string) => void;
    disabled?: boolean;
}

export function StringFeatureMenuItem({
    label,
    width,
    placeholder,
    password,
    value,
    setValue,
    disabled,
}: StringFeatureMenuItemProps) {
    return (
        <MenuItem>
            <FormControl variant="standard" sx={{ width: "100%" }} disabled={disabled}>
                <Typography variant="body2">{label}</Typography>
                <TextField
                    variant="standard"
                    type={password ? "password" : undefined}
                    {...(width !== undefined ? { sx: { width } } : {})}
                    value={value}
                    placeholder={placeholder}
                    onChange={(event) => setValue(event.target.value)}
                    fullWidth
                    disabled={disabled}
                />
            </FormControl>
        </MenuItem>
    );
}

export interface MenuOrigin {
    vertical: "top" | "center" | "bottom";
    horizontal: "left" | "center" | "right";
}

const defaultMenuOrigin: MenuOrigin = {
    vertical: "top",
    horizontal: "left",
};

export interface SubMenuItemProps {
    label: React.ReactNode;
    arrowIcon?: boolean;
    parentOrigin?: MenuOrigin;
    children: React.ReactNode;
}

export function SubMenuItem({
    label,
    arrowIcon = false,
    parentOrigin = defaultMenuOrigin,
    children,
}: SubMenuItemProps) {
    const [anchorEl, setAnchorEl] = React.useState<HTMLElement | null>(null);
    const onClick = React.useCallback((event: React.MouseEvent<HTMLElement>) => setAnchorEl(event.currentTarget), []);
    const closeMenu = React.useCallback(() => setAnchorEl(null), []);
    const anchorOrigin: MenuOrigin = React.useMemo(
        () => ({
            vertical: parentOrigin.vertical,
            horizontal:
                parentOrigin.horizontal === "left" ? "right" : parentOrigin.horizontal === "center" ? "center" : "left",
        }),
        [parentOrigin],
    );
    return (
        <>
            <MenuItem onClick={onClick}>
                {arrowIcon && parentOrigin.horizontal === "right" && (
                    <>
                        <SubMenuIconRight style={{ marginRight: "auto" }} />
                        &nbsp;
                    </>
                )}
                {label}
                {arrowIcon && parentOrigin.horizontal !== "right" && (
                    <>
                        &nbsp;
                        <SubMenuIconLeft style={{ marginLeft: "auto" }} />
                    </>
                )}
            </MenuItem>
            <Menu
                anchorEl={anchorEl}
                open={Boolean(anchorEl)}
                onClose={closeMenu}
                anchorOrigin={anchorOrigin}
                transformOrigin={parentOrigin}
            >
                {children}
            </Menu>
        </>
    );
}

export interface MenuButtonProps {
    open: boolean;
    onChange: (open: boolean) => void;
    origin?: MenuOrigin;
    icon: React.ReactNode;
    children: React.ReactNode;
    iconButtonProps?: Omit<React.ComponentProps<typeof IconButton>, "ref" | "onClick">;
}

export function MenuButton({
    open,
    onChange,
    origin = defaultMenuOrigin,
    icon,
    children,
    iconButtonProps,
}: MenuButtonProps) {
    const [anchorEl, setAnchorEl] = React.useState<HTMLElement | null>(null);
    const onClick = React.useCallback(() => onChange(!open), [open, onChange]);
    const onClose = React.useCallback(() => onChange(false), [onChange]);
    return (
        <>
            <IconButton ref={setAnchorEl} onClick={onClick} {...iconButtonProps}>
                {icon}
            </IconButton>
            <Menu
                anchorEl={anchorEl}
                open={open}
                onClose={onClose}
                anchorOrigin={{
                    vertical: origin.vertical === "top" ? "bottom" : "top",
                    horizontal: origin.horizontal,
                }}
                transformOrigin={origin}
            >
                {children}
            </Menu>
        </>
    );
}
