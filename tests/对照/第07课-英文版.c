#include <stdio.h>

int main()
{
    int 和 = 0;
    for (int i = 1; i <= 100; i = i + 1)
    {
        和 = 和 + i;
    }
    printf("1 加到 100 是 %d\n", 和);
    return 0;
}
