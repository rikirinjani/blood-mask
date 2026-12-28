USE `synthetic`;
CREATE TABLE `t` (`c` varchar(50) COLLATE utf8mb4_general_ci DEFAULT '') ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Anna Example');
/*!50001 SET @SAVED_CS_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!50001 SET @SAVED_CS_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!50001 SET @SAVED_COL_CONNECTION=@@COLLATION_CONNECTION */;
/*!50001 SET character_set_client  = latin1 */;
/*!50001 SET character_set_results = latin1 */;
/*!50001 SET collation_connection  = latin1_swedish_ci */;
/*!50001 CREATE ALGORITHM=UNDEFINED */
/*!50013 DEFINER=`root`@`localhost` SQL SECURITY DEFINER */
/*!50001 VIEW `v` AS SELECT `c` AS `c` FROM `t` */;
/*!50001 SET character_set_client  = @SAVED_CS_CLIENT */;
/*!50001 SET character_set_results = @SAVED_CS_RESULTS */;
/*!50001 SET collation_connection  = @SAVED_COL_CONNECTION */;
