import { Icon } from "@mui/material";
import { css } from "@emotion/css";

const imageIcon = css({
    display: "flex",
    height: "inherit",
    width: "inherit",
});

export function SVGIcon({ src }: { src: string }) {
    return (
        <Icon sx={{ textAlign: "center" }}>
            <img className={imageIcon} src={src} />
        </Icon>
    );
}
