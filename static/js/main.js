// AI-Powered Library Management System
// Client-side interactions and dashboard charts

document.addEventListener('DOMContentLoaded', function () {
    // 1. Mobile Sidebar Toggle
    const sidebarToggle = document.getElementById('sidebarToggle');
    const appSidebar = document.querySelector('.app-sidebar');

    if (sidebarToggle && appSidebar) {
        sidebarToggle.addEventListener('click', function () {
            appSidebar.classList.toggle('show');
        });

        // Close sidebar if user clicks outside of it on mobile
        document.addEventListener('click', function (event) {
            const isClickInsideSidebar = appSidebar.contains(event.target);
            const isClickInsideToggle = sidebarToggle.contains(event.target);

            if (!isClickInsideSidebar && !isClickInsideToggle && appSidebar.classList.contains('show')) {
                appSidebar.classList.remove('show');
            }
        });
    }

    // 2. Load Chart.js Visualizations
    const chartElements = {
        categoryBooks: document.getElementById('categoryBooksChart'),
        monthlyIssues: document.getElementById('monthlyIssuesChart'),
        fineTrends: document.getElementById('fineTrendsChart'),
        popularBooks: document.getElementById('popularBooksChart')
    };

    // Shared Chart Style Options
    const chartDefaults = {
        color: '#9ca3af', // Gray text
        font: {
            family: "'Inter', sans-serif"
        },
        grid: {
            color: 'rgba(255, 255, 255, 0.05)',
            drawTicks: false
        }
    };

    // Helper to decode JSON safe attributes
    function getChartData(elementId) {
        const el = document.getElementById(elementId);
        if (!el) return null;
        try {
            return JSON.parse(el.getAttribute('data-chart-value'));
        } catch (e) {
            console.error('Failed to parse chart data for ' + elementId, e);
            return null;
        }
    }

    // A. Category-wise Books Chart (Donut)
    if (chartElements.categoryBooks) {
        const dataVal = getChartData('categoryBooksChart');
        if (dataVal) {
            new Chart(chartElements.categoryBooks, {
                type: 'doughnut',
                data: {
                    labels: dataVal.labels,
                    datasets: [{
                        data: dataVal.data,
                        backgroundColor: [
                            'rgba(99, 102, 241, 0.7)',  // Indigo
                            'rgba(168, 85, 247, 0.7)', // Purple
                            'rgba(16, 185, 129, 0.7)',  // Emerald
                            'rgba(6, 182, 212, 0.7)',  // Cyan
                            'rgba(245, 158, 11, 0.7)',  // Amber
                            'rgba(244, 63, 94, 0.7)',   // Rose
                            'rgba(59, 130, 246, 0.7)',  // Blue
                            'rgba(236, 72, 153, 0.7)'   // Pink
                        ],
                        borderColor: 'rgba(17, 24, 39, 0.8)',
                        borderWidth: 2
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'right',
                            labels: {
                                color: chartDefaults.color,
                                font: chartDefaults.font
                            }
                        }
                    }
                }
            });
        }
    }

    // B. Monthly Issues vs Returns (Bar Chart)
    if (chartElements.monthlyIssues) {
        const dataVal = getChartData('monthlyIssuesChart');
        if (dataVal) {
            new Chart(chartElements.monthlyIssues, {
                type: 'bar',
                data: {
                    labels: dataVal.labels,
                    datasets: [
                        {
                            label: 'Books Issued',
                            data: dataVal.issues,
                            backgroundColor: 'rgba(99, 102, 241, 0.65)',
                            borderColor: '#6366f1',
                            borderWidth: 1,
                            borderRadius: 4
                        },
                        {
                            label: 'Books Returned',
                            data: dataVal.returns,
                            backgroundColor: 'rgba(16, 185, 129, 0.65)',
                            borderColor: '#10b981',
                            borderWidth: 1,
                            borderRadius: 4
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            labels: { color: chartDefaults.color, font: chartDefaults.font }
                        }
                    },
                    scales: {
                        x: {
                            grid: { display: false },
                            ticks: { color: chartDefaults.color, font: chartDefaults.font }
                        },
                        y: {
                            grid: { color: chartDefaults.grid.color },
                            ticks: { color: chartDefaults.color, font: chartDefaults.font, stepSize: 1 }
                        }
                    }
                }
            });
        }
    }

    // C. Fine Collection Trends (Line Chart)
    if (chartElements.fineTrends) {
        const dataVal = getChartData('fineTrendsChart');
        if (dataVal) {
            new Chart(chartElements.fineTrends, {
                type: 'line',
                data: {
                    labels: dataVal.labels,
                    datasets: [{
                        label: 'Fines Collected ($)',
                        data: dataVal.data,
                        borderColor: '#a855f7',
                        backgroundColor: 'rgba(168, 85, 247, 0.1)',
                        fill: true,
                        tension: 0.4,
                        borderWidth: 3,
                        pointBackgroundColor: '#a855f7',
                        pointBorderColor: '#ffffff',
                        pointHoverRadius: 7
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            labels: { color: chartDefaults.color, font: chartDefaults.font }
                        }
                    },
                    scales: {
                        x: {
                            grid: { display: false },
                            ticks: { color: chartDefaults.color, font: chartDefaults.font }
                        },
                        y: {
                            grid: { color: chartDefaults.grid.color },
                            ticks: { color: chartDefaults.color, font: chartDefaults.font }
                        }
                    }
                }
            });
        }
    }

    // D. Most Borrowed Books (Horizontal Bar Chart)
    if (chartElements.popularBooks) {
        const dataVal = getChartData('popularBooksChart');
        if (dataVal) {
            new Chart(chartElements.popularBooks, {
                type: 'bar',
                data: {
                    labels: dataVal.labels,
                    datasets: [{
                        label: 'Times Borrowed',
                        data: dataVal.data,
                        backgroundColor: 'rgba(6, 182, 212, 0.65)',
                        borderColor: '#06b6d4',
                        borderWidth: 1,
                        borderRadius: 4
                    }]
                },
                options: {
                    indexAxis: 'y',
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false }
                    },
                    scales: {
                        x: {
                            grid: { color: chartDefaults.grid.color },
                            ticks: { color: chartDefaults.color, font: chartDefaults.font, stepSize: 1 }
                        },
                        y: {
                            grid: { display: false },
                            ticks: { color: chartDefaults.color, font: chartDefaults.font }
                        }
                    }
                }
            });
        }
    }
});
