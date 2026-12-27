/*M!999999\- enable the sandbox mode */ 
/*M!100617 SET @OLD_NOTE_VERBOSITY=@@NOTE_VERBOSITY, NOTE_VERBOSITY=0 */;
USE `synthetic`;
CREATE TABLE `t` (`name` varchar(50) COLLATE utf8mb4_general_ci, `code` varchar(50) COLLATE utf8mb4_general_ci, `note` varchar(200)) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('Alice Exampleton','Exampleton','hello');
/*M!100617 SET NOTE_VERBOSITY=@OLD_NOTE_VERBOSITY */;
