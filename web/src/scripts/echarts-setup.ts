// Solo los módulos de ECharts que uso (menos peso).
import * as echarts from 'echarts/core';
import { LineChart, ScatterChart, CustomChart } from 'echarts/charts';
import { GridComponent, MarkLineComponent, TooltipComponent } from 'echarts/components';
import { SVGRenderer } from 'echarts/renderers';

echarts.use([LineChart, ScatterChart, CustomChart, GridComponent, MarkLineComponent, TooltipComponent, SVGRenderer]);

export { echarts };
