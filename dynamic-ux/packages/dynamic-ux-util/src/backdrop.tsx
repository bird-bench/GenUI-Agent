import React from "react";
import Backdrop from "@mui/material/Backdrop";
import CircularProgress from "@mui/material/CircularProgress";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";

export interface AbortableBackdropProps {
    open: boolean;
    onEscape: () => void;
}

export function AbortableBackdrop({ open, onEscape }: AbortableBackdropProps) {
    const onEscapeRef = React.useRef(onEscape);
    onEscapeRef.current = onEscape;

    const openRef = React.useRef(open);
    openRef.current = open;

    React.useEffect(() => {
        const onKeyDown = (event: KeyboardEvent) => {
            if (openRef.current && event.key === "Escape") {
                event.preventDefault();
                onEscapeRef.current();
            }
        };

        window.addEventListener("keydown", onKeyDown);
        return () => window.removeEventListener("keydown", onKeyDown);
    }, []);

    return (
        <Backdrop
            open={open}
            sx={(theme) => ({
                position: "absolute",
                backgroundColor: "rgba(255,255,255,0.66)",
                zIndex: theme.zIndex.drawer + 1,
            })}
        >
            <Stack spacing={2} alignItems="center">
                <CircularProgress />
                <Typography color="primary">Press Esc to cancel</Typography>
            </Stack>
        </Backdrop>
    );
}
