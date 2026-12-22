pragma Ada_2022;
with AUnit.Test_Suites;

package Aegis_Spark_Suite is

   function Suite return AUnit.Test_Suites.Access_Test_Suite;
   pragma No_Inline (Suite);

end Aegis_Spark_Suite;
