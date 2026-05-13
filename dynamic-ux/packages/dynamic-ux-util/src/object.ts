export function arrayEquals<T>(a: T[], b: T[], equals: (a: T, b: T) => boolean = Object.is): boolean {
    return a.length === b.length && a.every((value, index) => equals(value, b[index]));
}
