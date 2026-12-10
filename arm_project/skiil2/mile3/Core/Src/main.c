/* USER CODE BEGIN Header */
/*
 * STM32F401RE - FreeRTOS ADC Telemetry,
 * Heartbeat LED and Alarm System
 */
/* USER CODE END Header */

#include "main.h"
#include "cmsis_os2.h"
#include <stdio.h>
#include <string.h>
#include <stdint.h>

/* Peripheral Handles */

ADC_HandleTypeDef hadc1;
UART_HandleTypeDef huart2;


/* Sensor Message Structure */

typedef struct
{
    uint16_t adc_raw;
    uint8_t pot_pct;
    uint32_t timestamp_ms;

} SensorMsg_t;


/* RTOS Handles */

static osThreadId_t heartbeatHandle;
static osThreadId_t sensorHandle;
static osThreadId_t telemetryAlarmHandle;

static osMessageQueueId_t sensorQueueHandle;
static osMutexId_t uartMutexHandle;


/* RTOS Task Attributes */

static const osThreadAttr_t heartbeat_attr = {
    .name = "Heartbeat",
    .stack_size = 256 * 4,
    .priority = osPriorityLow
};

static const osThreadAttr_t sensor_attr = {
    .name = "SensorProd",
    .stack_size = 512 * 4,
    .priority = osPriorityNormal
};

static const osThreadAttr_t telem_attr = {
    .name = "TelemCons",
    .stack_size = 512 * 4,
    .priority = osPriorityAboveNormal
};


/* UART Mutex Attributes */

static const osMutexAttr_t uartMutex_attr = {
    .name = "uartMutex",
    .attr_bits = osMutexPrioInherit
};


/* Function Prototypes */

void SystemClock_Config(void);

static void MX_GPIO_Init(void);
static void MX_USART2_UART_Init(void);
static void MX_ADC1_Init(void);

static void App_RTOS_Init(void);

static void HeartbeatTask(void *argument);
static void SensorProducerTask(void *argument);
static void TelemetryAlarmTask(void *argument);

static void UART_Print_Safe(const char *s);
static uint16_t Read_Pot_Raw(void);

void Error_Handler(void);


/* USER CODE BEGIN 0 */


/* Safe UART Print Function */

static void UART_Print_Safe(const char *s)
{
    if ((s == NULL) || (huart2.Instance == NULL))
    {
        return;
    }

    if ((osKernelGetState() == osKernelRunning) &&
        (uartMutexHandle != NULL))
    {
        if (osMutexAcquire(uartMutexHandle,
                           osWaitForever) == osOK)
        {
            HAL_UART_Transmit(&huart2,
                              (uint8_t *)s,
                              (uint16_t)strlen(s),
                              HAL_MAX_DELAY);

            osMutexRelease(uartMutexHandle);
        }
    }
    else
    {
        HAL_UART_Transmit(&huart2,
                          (uint8_t *)s,
                          (uint16_t)strlen(s),
                          HAL_MAX_DELAY);
    }
}


/* Read Potentiometer ADC Value */

static uint16_t Read_Pot_Raw(void)
{
    uint16_t value = 0;

    if (HAL_ADC_Start(&hadc1) == HAL_OK)
    {
        if (HAL_ADC_PollForConversion(&hadc1, 10) == HAL_OK)
        {
            value = (uint16_t)HAL_ADC_GetValue(&hadc1);
        }

        HAL_ADC_Stop(&hadc1);
    }

    return value;
}


/* Heartbeat Task */

static void HeartbeatTask(void *argument)
{
    (void)argument;

    for (;;)
    {
        HAL_GPIO_TogglePin(GPIOA, LED1_Pin);

        osDelay(200);
    }
}


/* Sensor Producer Task */

static void SensorProducerTask(void *argument)
{
    (void)argument;

    SensorMsg_t msg;

    for (;;)
    {
        msg.adc_raw = Read_Pot_Raw();

        msg.pot_pct =
            (uint8_t)(((uint32_t)msg.adc_raw * 100U) / 4095U);

        msg.timestamp_ms = osKernelGetTickCount();

        /* Send data to FIFO Message Queue */

        osMessageQueuePut(sensorQueueHandle,
                          &msg,
                          0,
                          10);

        osDelay(250);
    }
}


/* Telemetry Alarm Task */

static void TelemetryAlarmTask(void *argument)
{
    (void)argument;

    SensorMsg_t rx;

    char buffer[128];

    for (;;)
    {
        /* Wait for sensor data from Queue */

        if (osMessageQueueGet(sensorQueueHandle,
                              &rx,
                              NULL,
                              osWaitForever) == osOK)
        {
            uint32_t free_stack =
                osThreadGetStackSpace(telemetryAlarmHandle);

            snprintf(buffer,
                     sizeof(buffer),
                     "[QUEUE RX t=%lu ms] ADC=%4u | Pot=%3u%% | StackFree=%lu B\r\n",
                     (unsigned long)rx.timestamp_ms,
                     (unsigned int)rx.adc_raw,
                     (unsigned int)rx.pot_pct,
                     (unsigned long)free_stack);

            UART_Print_Safe(buffer);


            /* Check Potentiometer Threshold */

            if (rx.pot_pct > 70U)
            {
                UART_Print_Safe(
                    "[ALARM] Threshold > 70%! Buzzer + RED LED ON\r\n"
                );

                HAL_GPIO_WritePin(GPIOA,
                                  BUZZER_Pin,
                                  GPIO_PIN_SET);

                HAL_GPIO_WritePin(GPIOC,
                                  RGB_RED_Pin,
                                  GPIO_PIN_SET);

                osDelay(120);

                HAL_GPIO_WritePin(GPIOA,
                                  BUZZER_Pin,
                                  GPIO_PIN_RESET);

                HAL_GPIO_WritePin(GPIOC,
                                  RGB_RED_Pin,
                                  GPIO_PIN_RESET);
            }
        }
    }
}


/* RTOS Initialization */

static void App_RTOS_Init(void)
{
    uartMutexHandle = osMutexNew(&uartMutex_attr);

    sensorQueueHandle = osMessageQueueNew(
        4,
        sizeof(SensorMsg_t),
        NULL
    );

    if ((uartMutexHandle == NULL) ||
        (sensorQueueHandle == NULL))
    {
        Error_Handler();
    }


    /* Create Heartbeat Task */

    heartbeatHandle = osThreadNew(
        HeartbeatTask,
        NULL,
        &heartbeat_attr
    );


    /* Create Sensor Producer Task */

    sensorHandle = osThreadNew(
        SensorProducerTask,
        NULL,
        &sensor_attr
    );


    /* Create Telemetry Alarm Task */

    telemetryAlarmHandle = osThreadNew(
        TelemetryAlarmTask,
        NULL,
        &telem_attr
    );


    if ((heartbeatHandle == NULL) ||
        (sensorHandle == NULL) ||
        (telemetryAlarmHandle == NULL))
    {
        Error_Handler();
    }
}


/* USER CODE END 0 */


/* Main Function */

int main(void)
{
    HAL_Init();

    SystemClock_Config();

    MX_GPIO_Init();

    MX_USART2_UART_Init();

    MX_ADC1_Init();


    /* Initialize RTOS Kernel */

    if (osKernelInitialize() != osOK)
    {
        Error_Handler();
    }


    /* Initialize Application Tasks */

    App_RTOS_Init();


    /* Start RTOS Scheduler */

    if (osKernelStart() != osOK)
    {
        Error_Handler();
    }


    while (1)
    {
    }
}


/* System Clock Configuration */

void SystemClock_Config(void)
{
    RCC_OscInitTypeDef RCC_OscInitStruct = {0};

    RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};


    __HAL_RCC_PWR_CLK_ENABLE();

    __HAL_PWR_VOLTAGESCALING_CONFIG(
        PWR_REGULATOR_VOLTAGE_SCALE2
    );


    RCC_OscInitStruct.OscillatorType =
        RCC_OSCILLATORTYPE_HSI;

    RCC_OscInitStruct.HSIState = RCC_HSI_ON;

    RCC_OscInitStruct.HSICalibrationValue =
        RCC_HSICALIBRATION_DEFAULT;

    RCC_OscInitStruct.PLL.PLLState = RCC_PLL_ON;

    RCC_OscInitStruct.PLL.PLLSource = RCC_PLLSOURCE_HSI;

    RCC_OscInitStruct.PLL.PLLM = 16;

    RCC_OscInitStruct.PLL.PLLN = 336;

    RCC_OscInitStruct.PLL.PLLP = RCC_PLLP_DIV4;

    RCC_OscInitStruct.PLL.PLLQ = 7;


    if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK)
    {
        Error_Handler();
    }


    RCC_ClkInitStruct.ClockType =
        RCC_CLOCKTYPE_HCLK |
        RCC_CLOCKTYPE_SYSCLK |
        RCC_CLOCKTYPE_PCLK1 |
        RCC_CLOCKTYPE_PCLK2;

    RCC_ClkInitStruct.SYSCLKSource =
        RCC_SYSCLKSOURCE_PLLCLK;

    RCC_ClkInitStruct.AHBCLKDivider =
        RCC_SYSCLK_DIV1;

    RCC_ClkInitStruct.APB1CLKDivider =
        RCC_HCLK_DIV2;

    RCC_ClkInitStruct.APB2CLKDivider =
        RCC_HCLK_DIV1;


    if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct,
                            FLASH_LATENCY_2) != HAL_OK)
    {
        Error_Handler();
    }
}


/* ADC1 Initialization */

static void MX_ADC1_Init(void)
{
    ADC_ChannelConfTypeDef channel_config = {0};


    hadc1.Instance = ADC1;

    hadc1.Init.ClockPrescaler =
        ADC_CLOCK_SYNC_PCLK_DIV4;

    hadc1.Init.Resolution =
        ADC_RESOLUTION_12B;

    hadc1.Init.ScanConvMode = DISABLE;

    hadc1.Init.ContinuousConvMode = DISABLE;

    hadc1.Init.DiscontinuousConvMode = DISABLE;

    hadc1.Init.ExternalTrigConvEdge =
        ADC_EXTERNALTRIGCONVEDGE_NONE;

    hadc1.Init.ExternalTrigConv =
        ADC_SOFTWARE_START;

    hadc1.Init.DataAlign = ADC_DATAALIGN_RIGHT;

    hadc1.Init.NbrOfConversion = 1;

    hadc1.Init.DMAContinuousRequests = DISABLE;

    hadc1.Init.EOCSelection = ADC_EOC_SINGLE_CONV;


    if (HAL_ADC_Init(&hadc1) != HAL_OK)
    {
        Error_Handler();
    }


    channel_config.Channel = ADC_CHANNEL_0;

    channel_config.Rank = 1;

    channel_config.SamplingTime =
        ADC_SAMPLETIME_3CYCLES;


    if (HAL_ADC_ConfigChannel(&hadc1,
                              &channel_config) != HAL_OK)
    {
        Error_Handler();
    }
}


/* USART2 Initialization */

static void MX_USART2_UART_Init(void)
{
    huart2.Instance = USART2;

    huart2.Init.BaudRate = 115200;

    huart2.Init.WordLength = UART_WORDLENGTH_8B;

    huart2.Init.StopBits = UART_STOPBITS_1;

    huart2.Init.Parity = UART_PARITY_NONE;

    huart2.Init.Mode = UART_MODE_TX_RX;

    huart2.Init.HwFlowCtl = UART_HWCONTROL_NONE;

    huart2.Init.OverSampling = UART_OVERSAMPLING_16;


    if (HAL_UART_Init(&huart2) != HAL_OK)
    {
        Error_Handler();
    }
}


/* GPIO Initialization */

static void MX_GPIO_Init(void)
{
    GPIO_InitTypeDef GPIO_InitStruct = {0};


    __HAL_RCC_GPIOC_CLK_ENABLE();

    __HAL_RCC_GPIOH_CLK_ENABLE();

    __HAL_RCC_GPIOA_CLK_ENABLE();

    __HAL_RCC_GPIOB_CLK_ENABLE();


    /* Reset Output Pins */

    HAL_GPIO_WritePin(GPIOC,
                      RGB_RED_Pin | LED4_Pin,
                      GPIO_PIN_RESET);

    HAL_GPIO_WritePin(GPIOA,
                      LED1_Pin | BUZZER_Pin,
                      GPIO_PIN_RESET);


    /* Potentiometer PA0 - ADC Input */

    GPIO_InitStruct.Pin = GPIO_PIN_0;

    GPIO_InitStruct.Mode = GPIO_MODE_ANALOG;

    GPIO_InitStruct.Pull = GPIO_NOPULL;

    HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);


    /* User Button PC13 */

    GPIO_InitStruct.Pin = GPIO_PIN_13;

    GPIO_InitStruct.Mode = GPIO_MODE_IT_RISING;

    GPIO_InitStruct.Pull = GPIO_NOPULL;

    HAL_GPIO_Init(GPIOC, &GPIO_InitStruct);


    /* RGB Red LED and LED4 */

    GPIO_InitStruct.Pin = RGB_RED_Pin | LED4_Pin;

    GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;

    GPIO_InitStruct.Pull = GPIO_NOPULL;

    GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;

    HAL_GPIO_Init(GPIOC, &GPIO_InitStruct);


    /* LED1 and Buzzer */

    GPIO_InitStruct.Pin = LED1_Pin | BUZZER_Pin;

    GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;

    GPIO_InitStruct.Pull = GPIO_NOPULL;

    GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;

    HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);


    HAL_NVIC_SetPriority(EXTI15_10_IRQn, 5, 0);

    HAL_NVIC_EnableIRQ(EXTI15_10_IRQn);
}


/* Error Handler */

void Error_Handler(void)
{
    __disable_irq();

    while (1)
    {
    }
}
