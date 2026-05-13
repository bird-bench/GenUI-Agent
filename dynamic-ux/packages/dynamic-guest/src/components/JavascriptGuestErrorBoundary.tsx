import React from "react";

export interface JavascriptGuestErrorBoundaryProps {
    onError: (error: unknown, errorInfo: React.ErrorInfo) => void;
    children: React.ReactNode;
}

export class JavascriptGuestErrorBoundary extends React.Component<JavascriptGuestErrorBoundaryProps> {
    state: { hasError: boolean };

    constructor(props: JavascriptGuestErrorBoundaryProps) {
        super(props);
        this.state = { hasError: false };
    }

    static getDerivedStateFromError() {
        return { hasError: true };
    }

    componentDidCatch(error: unknown, errorInfo: React.ErrorInfo) {
        this.props.onError(error, errorInfo);
    }

    render() {
        if (this.state.hasError) {
            return "⛔";
        }
        return this.props.children;
    }
}
