export async function submitData(data: object): Promise<void> {
    // write to local storage
    localStorage.setItem('userState', JSON.stringify(data));
}
