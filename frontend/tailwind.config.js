/** @type {import('tailwindcss').Config} */
export default {
    content: [
        "./index.html",
        "./src/**/*.{vue,js,ts,jsx,tsx}",
    ],
    theme: {
        extend: {
            colors: {
                primary: {
                    50: '#fdf2f8',
                    100: '#fce7f3',
                    200: '#fbcfe8',
                    300: '#f9a8d4',
                    400: '#f472b6',
                    500: '#9B2577',
                    600: '#9B2577',
                    700: '#7c1d61',
                    800: '#5d1649',
                    900: '#3e0f30',
                    950: '#1f0718',
                },
                secondary: {
                    50: '#f0f9ff',
                    100: '#e0f2fe',
                    200: '#bae6fd',
                    300: '#7dd3fc',
                    400: '#38bdf8',
                    500: '#0693e3',
                    600: '#0284c7',
                    700: '#0369a1',
                    800: '#075985',
                    900: '#0c4a6e',
                    950: '#082f49',
                },
                success: {
                    400: '#7bdcb5',
                    500: '#00d084',
                    600: '#00b76f',
                },
                narada: {
                    purple: '#9B2577',
                    blue: '#0693e3',
                    green: '#00d084',
                    lightGreen: '#7bdcb5',
                    lightBlue: '#8ed1fc',
                    dark: '#1F1534'
                }
            }
        },
    },
    plugins: [
        require('@tailwindcss/forms'),
        require('@tailwindcss/typography'),
    ],
}
